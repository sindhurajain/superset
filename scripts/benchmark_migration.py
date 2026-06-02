# Licensed to the Apache Software Foundation (ASF) under one
# or more contributor license agreements.  See the NOTICE file
# distributed with this work for additional information
# regarding copyright ownership.  The ASF licenses this file
# to you under the Apache License, Version 2.0 (the
# "License"); you may not use this file except in compliance
# with the License.  You may obtain a copy of the License at
#
#   http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing,
# software distributed under the License is distributed on an
# "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
# KIND, either express or implied.  See the License for the
# specific language governing permissions and limitations
# under the License.
import importlib.util
import logging
import re
import time
from collections import defaultdict
from graphlib import TopologicalSorter
from inspect import getsource
from pathlib import Path
from types import ModuleType
from typing import Any

import click
from flask import current_app
from flask_appbuilder import Model
from flask_migrate import downgrade, upgrade
from progress.bar import ChargingBar
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.ext.automap import automap_base

from superset import db
from superset.utils.mock_data import add_sample_rows

logger = logging.getLogger(__name__)


def import_migration_script(filepath: Path) -> ModuleType:
    """
    Import migration script as if it were a module.
    """
    spec = importlib.util.spec_from_file_location(filepath.stem, filepath)
    if spec is None or spec.loader is None:
        raise ImportError(f"No module spec found in location: `{filepath}`")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def extract_modified_tables(module: ModuleType) -> set[str]:
    """
    Extract the tables being modified by a migration script.

    This function uses a simple approach of looking at the source code of
    the migration script looking for patterns. It could be improved by
    actually traversing the AST.
    """

    tables: set[str] = set()
    for function_name in ("upgrade", "downgrade"):
        source = getsource(getattr(module, function_name))
        tables.update(re.findall(r'alter_table\(\s*"(\w+?)"\s*\)', source, re.DOTALL))
        tables.update(re.findall(r'add_column\(\s*"(\w+?)"\s*,', source, re.DOTALL))
        tables.update(re.findall(r'drop_column\(\s*"(\w+?)"\s*,', source, re.DOTALL))

    return tables


def _collect_tables_from_module_objects(module: ModuleType) -> set[str]:
    """Traverse module-level objects to discover tables referenced via __tablename__."""
    tables: set[str] = set()
    queue = list(module.__dict__.values())
    while queue:
        obj = queue.pop()
        tablename = getattr(obj, "__tablename__", None)
        if tablename is not None:
            tables.add(tablename)
        elif isinstance(obj, list):
            queue.extend(obj)
        elif isinstance(obj, dict):
            queue.extend(obj.values())
    return tables


def _build_models_from_tables(tables: set[str]) -> list[type[Model]]:
    """Build automapped SQLAlchemy models for the given table names,
    following foreign key references to include related tables."""
    sqlalchemy_uri = current_app.config["SQLALCHEMY_DATABASE_URI"]
    engine = create_engine(sqlalchemy_uri)
    Base = automap_base()  # noqa: N806
    Base.prepare(engine, reflect=True)

    models: list[type[Model]] = []
    seen: set[str] = set()
    while tables:
        table = tables.pop()
        seen.add(table)
        try:
            model = getattr(Base.classes, table)
        except AttributeError:
            continue
        model.__tablename__ = table
        models.append(model)

        inspector = inspect(model)
        for column in inspector.columns.values():
            for foreign_key in column.foreign_keys:
                fk_table = foreign_key.column.table.name
                if fk_table not in seen:
                    tables.add(fk_table)
    return models


def _sort_models_topologically(models: list[type[Model]]) -> list[type[Model]]:
    """Sort models in topological order based on foreign key dependencies."""
    sorter: TopologicalSorter[Any] = TopologicalSorter()
    for model in models:
        inspector = inspect(model)
        dependent_tables = [
            foreign_key.column.table.name
            for column in inspector.columns.values()
            for foreign_key in column.foreign_keys
            if foreign_key.column.table.name != model.__tablename__
        ]
        sorter.add(model.__tablename__, *dependent_tables)
    order = list(sorter.static_order())
    return sorted(models, key=lambda m: order.index(m.__tablename__))


def find_models(module: ModuleType) -> list[type[Model]]:
    """
    Find all models in a migration script.
    """
    tables = extract_modified_tables(module)
    tables.update(_collect_tables_from_module_objects(module))
    models = _build_models_from_tables(tables)
    return _sort_models_topologically(models)


def _get_current_revision() -> str | None:
    """Retrieve the current Alembic migration revision from the database."""
    return db.session.execute(text("SELECT version_num FROM alembic_version")).scalar()


def _add_model_entities(
    model: type[Model],
    count: int,
) -> list[Model]:
    """Generate sample entities for a model and persist them."""
    entities: list[Model] = []
    click.echo(f"- Adding {count} entities to the {model.__name__} model")
    bar = ChargingBar("Processing", max=count)
    try:
        for entity in add_sample_rows(model, count):
            entities.append(entity)
            bar.next()
    except Exception:
        db.session.rollback()
        raise
    bar.finish()
    db.session.add_all(entities)
    db.session.commit()
    return entities


def _run_scaled_benchmarks(
    models: list[type[Model]],
    model_rows: dict[type[Model], int],
    down_revision: str,
    revision: str,
    limit: int,
    auto_cleanup: bool,
) -> tuple[dict[str, float], dict[type[Model], list[Model]]]:
    """Run upgrade benchmarks at increasing entity counts (10, 100, 1000, ...)."""
    results: dict[str, float] = {}
    new_models: dict[type[Model], list[Model]] = defaultdict(list)
    min_entities = 10

    while min_entities <= limit:
        downgrade(revision=down_revision)
        click.echo(f"Running with at least {min_entities} entities of each model")
        for model in models:
            missing = min_entities - model_rows[model]
            if missing > 0:
                entities = _add_model_entities(model, missing)
                model_rows[model] = min_entities
                if auto_cleanup:
                    new_models[model].extend(entities)

        start = time.time()
        upgrade(revision=revision)
        duration = time.time() - start
        click.echo(
            f"Migration for {min_entities}+ entities took: {duration:.2f} seconds"
        )
        results[f"{min_entities}+"] = duration
        min_entities *= 10

    return results, new_models


@click.command()
@click.argument("filepath")
@click.option("--limit", default=1000, help="Maximum number of entities.")
@click.option("--force", is_flag=True, help="Do not prompt for confirmation.")
@click.option("--no-auto-cleanup", is_flag=True, help="Do not remove created models.")
def main(
    filepath: str,
    limit: int = 1000,
    force: bool = False,
    no_auto_cleanup: bool = False,
) -> None:
    auto_cleanup = not no_auto_cleanup
    click.echo(f"Importing migration script: {filepath}")
    module = import_migration_script(Path(filepath))

    revision: str = getattr(module, "revision", "")
    down_revision: str = getattr(module, "down_revision", "")
    if not revision or not down_revision:
        raise ValueError(
            "Not a valid migration script, couldn't find down_revision/revision"
        )

    click.echo(f"Migration goes from {down_revision} to {revision}")
    current_revision = _get_current_revision()
    click.echo(f"Current version of the DB is {current_revision}")

    if current_revision != down_revision:
        if not force:
            click.confirm(
                "\nRunning benchmark will downgrade the Superset DB to "
                f"{down_revision} and upgrade to {revision} again. There may "
                "be data loss in downgrades. Continue?",
                abort=True,
            )
        downgrade(revision=down_revision)

    click.echo("\nIdentifying models used in the migration:")
    models = find_models(module)
    model_rows: dict[type[Model], int] = {}
    for model in models:
        rows = db.session.query(model).count()
        click.echo(f"- {model.__name__} ({rows} rows in table {model.__tablename__})")
        model_rows[model] = rows

    click.echo("Benchmarking migration")
    start = time.time()
    upgrade(revision=revision)
    duration = time.time() - start
    click.echo(f"Migration on current DB took: {duration:.2f} seconds")

    results: dict[str, float] = {"Current": duration}
    scaled_results, new_models = _run_scaled_benchmarks(
        models,
        model_rows,
        down_revision,
        revision,
        limit,
        auto_cleanup,
    )
    results.update(scaled_results)

    click.echo("\nResults:\n")
    for label, duration in results.items():
        click.echo(f"{label}: {duration:.2f} s")

    if auto_cleanup:
        click.echo("Cleaning up DB")
        for model, entities in reversed(new_models.items()):
            db.session.query(model).filter(
                model.id.in_(entity.id for entity in entities)
            ).delete(synchronize_session=False)
        db.session.commit()

    if current_revision != revision and not force:
        click.confirm(f"\nRevert DB to {revision}?", abort=True)
        upgrade(revision=revision)
        click.echo("Reverted")


if __name__ == "__main__":
    from superset.app import create_app

    app = create_app()
    with app.app_context():
        # pylint: disable=no-value-for-parameter
        main()
