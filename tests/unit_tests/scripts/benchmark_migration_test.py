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
from pathlib import Path
from types import ModuleType
from unittest.mock import MagicMock

import pytest

from scripts.benchmark_migration import (
    _collect_tables_from_module_objects,
    extract_modified_tables,
    import_migration_script,
)


def test_import_migration_script_valid(tmp_path: Path) -> None:
    script = tmp_path / "test_migration.py"
    script.write_text("revision = 'abc123'\n")
    module = import_migration_script(script)
    assert module.revision == "abc123"  # type: ignore[attr-defined]


def test_import_migration_script_missing_file(tmp_path: Path) -> None:
    missing = tmp_path / "does_not_exist.py"
    with pytest.raises(ImportError):
        import_migration_script(missing)


def test_extract_modified_tables(tmp_path: Path) -> None:
    script = tmp_path / "migration_with_tables.py"
    script.write_text(
        "def upgrade():\n"
        '    op.alter_table("users")\n'
        '    op.add_column("orders", sa.Column("total", sa.Float()))\n'
        "\n"
        "def downgrade():\n"
        '    op.drop_column("orders", "total")\n'
    )
    module = import_migration_script(script)
    tables = extract_modified_tables(module)
    assert tables == {"users", "orders"}


def test_extract_modified_tables_no_matches(tmp_path: Path) -> None:
    script = tmp_path / "migration_empty.py"
    script.write_text("def upgrade():\n    pass\n\ndef downgrade():\n    pass\n")
    module = import_migration_script(script)
    tables = extract_modified_tables(module)
    assert tables == set()


def test_collect_tables_from_module_objects_with_tablename() -> None:
    module = ModuleType("fake_migration")
    obj = MagicMock()
    obj.__tablename__ = "metrics"
    module.__dict__["SomeModel"] = obj

    tables = _collect_tables_from_module_objects(module)
    assert "metrics" in tables


def test_collect_tables_from_module_objects_nested_in_list() -> None:
    module = ModuleType("fake_migration")
    obj = MagicMock()
    obj.__tablename__ = "dashboards"
    module.__dict__["models"] = [obj]

    tables = _collect_tables_from_module_objects(module)
    assert "dashboards" in tables


def test_collect_tables_from_module_objects_nested_in_dict() -> None:
    module = ModuleType("fake_migration")
    obj = MagicMock()
    obj.__tablename__ = "slices"
    module.__dict__["registry"] = {"chart": obj}

    tables = _collect_tables_from_module_objects(module)
    assert "slices" in tables


def test_collect_tables_from_module_objects_empty_module() -> None:
    module = ModuleType("empty")
    tables = _collect_tables_from_module_objects(module)
    assert tables == set()
