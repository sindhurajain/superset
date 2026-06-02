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
from unittest.mock import patch

import pytest
from marshmallow import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from superset.commands.explore.form_data.create import CreateFormDataCommand
from superset.commands.explore.form_data.parameters import CommandParameters
from superset.commands.temporary_cache.exceptions import TemporaryCacheCreateFailedError
from superset.utils.core import DatasourceType


def _make_command(**overrides: object) -> CreateFormDataCommand:
    defaults: dict[str, object] = {
        "datasource_id": 1,
        "datasource_type": DatasourceType.TABLE,
        "chart_id": 1,
        "tab_id": 1,
        "form_data": '{"test": "data"}',
    }
    defaults.update(overrides)
    return CreateFormDataCommand(CommandParameters(**defaults))  # type: ignore[arg-type]


def test_get_session_id_can_be_overridden():
    """Test that _get_session_id can be overridden in subclasses for custom behavior."""

    class CustomCreateFormDataCommand(CreateFormDataCommand):
        def _get_session_id(self) -> str:
            """Override to return custom session ID."""
            return "custom-session-id"

    cmd_params = CommandParameters(
        datasource_id=1,
        datasource_type=DatasourceType.TABLE,
        chart_id=1,
        tab_id=1,
        form_data='{"test": "data"}',
    )
    command = CustomCreateFormDataCommand(cmd_params)

    # Should return custom session ID without accessing Flask session
    session_id = command._get_session_id()
    assert session_id == "custom-session-id"


def test_run_uses_get_session_id():
    """Test that run() method uses _get_session_id for cache key generation."""
    command = _make_command()

    with (
        patch("superset.commands.explore.form_data.create.check_access"),
        patch("superset.commands.explore.form_data.create.cache_key") as mock_cache_key,
        patch(
            "superset.commands.explore.form_data.create.cache_manager"
        ) as mock_cache_manager,
        patch(
            "superset.commands.explore.form_data.create.random_key"
        ) as mock_random_key,
        patch(
            "superset.commands.explore.form_data.create.get_user_id"
        ) as mock_get_user_id,
        patch.object(
            command, "_get_session_id", return_value="test-session-id"
        ) as mock_get_session_id,
    ):
        mock_cache_manager.explore_form_data_cache.get.return_value = None
        mock_random_key.return_value = "random-key"
        mock_get_user_id.return_value = 1

        command.run()

        # Verify that _get_session_id was called
        mock_get_session_id.assert_called_once()

        # Verify that cache_key was called with the session ID from _get_session_id
        mock_cache_key.assert_called_once_with(
            "test-session-id", 1, 1, 1, DatasourceType.TABLE
        )


def test_run_generates_random_key_when_no_existing_key():
    """When the cache has no existing key, run() generates a random key."""
    command = _make_command()

    with (
        patch("superset.commands.explore.form_data.create.check_access"),
        patch("superset.commands.explore.form_data.create.cache_key"),
        patch(
            "superset.commands.explore.form_data.create.cache_manager"
        ) as mock_cache_manager,
        patch(
            "superset.commands.explore.form_data.create.random_key"
        ) as mock_random_key,
        patch("superset.commands.explore.form_data.create.get_user_id", return_value=1),
        patch.object(command, "_get_session_id", return_value="sid"),
    ):
        mock_cache_manager.explore_form_data_cache.get.return_value = None
        mock_random_key.return_value = "new-random-key"

        result = command.run()

        mock_random_key.assert_called_once()
        assert result == "new-random-key"


def test_run_reuses_existing_key_when_tab_id_set():
    """When the cache already holds a key and tab_id is set, reuse it."""
    command = _make_command(tab_id=5)

    with (
        patch("superset.commands.explore.form_data.create.check_access"),
        patch("superset.commands.explore.form_data.create.cache_key"),
        patch(
            "superset.commands.explore.form_data.create.cache_manager"
        ) as mock_cache_manager,
        patch(
            "superset.commands.explore.form_data.create.random_key"
        ) as mock_random_key,
        patch("superset.commands.explore.form_data.create.get_user_id", return_value=1),
        patch.object(command, "_get_session_id", return_value="sid"),
    ):
        mock_cache_manager.explore_form_data_cache.get.return_value = "existing-key"
        mock_random_key.return_value = "should-not-be-used"

        result = command.run()

        mock_random_key.assert_not_called()
        assert result == "existing-key"


def test_run_generates_random_key_when_tab_id_is_none():
    """When tab_id is None, always generate a random key even if cache has one."""
    command = _make_command(tab_id=None)

    with (
        patch("superset.commands.explore.form_data.create.check_access"),
        patch("superset.commands.explore.form_data.create.cache_key"),
        patch(
            "superset.commands.explore.form_data.create.cache_manager"
        ) as mock_cache_manager,
        patch(
            "superset.commands.explore.form_data.create.random_key"
        ) as mock_random_key,
        patch("superset.commands.explore.form_data.create.get_user_id", return_value=1),
        patch.object(command, "_get_session_id", return_value="sid"),
    ):
        mock_cache_manager.explore_form_data_cache.get.return_value = "existing-key"
        mock_random_key.return_value = "fresh-key"

        result = command.run()

        mock_random_key.assert_called_once()
        assert result == "fresh-key"


def test_run_stores_state_when_form_data_provided():
    """When form_data is provided, run() stores state in the cache."""
    command = _make_command(form_data='{"viz": "bar"}')

    with (
        patch("superset.commands.explore.form_data.create.check_access"),
        patch(
            "superset.commands.explore.form_data.create.cache_key",
            return_value="ctx-key",
        ),
        patch(
            "superset.commands.explore.form_data.create.cache_manager"
        ) as mock_cache_manager,
        patch(
            "superset.commands.explore.form_data.create.random_key",
            return_value="rk",
        ),
        patch("superset.commands.explore.form_data.create.get_user_id", return_value=7),
        patch.object(command, "_get_session_id", return_value="sid"),
    ):
        mock_cache_manager.explore_form_data_cache.get.return_value = None

        result = command.run()

        # State should have been written
        cache = mock_cache_manager.explore_form_data_cache
        cache.set.assert_any_call(
            "rk",
            {
                "owner": 7,
                "datasource_id": 1,
                "datasource_type": DatasourceType.TABLE,
                "chart_id": 1,
                "form_data": '{"viz": "bar"}',
            },
        )
        cache.set.assert_any_call("ctx-key", "rk")
        assert result == "rk"


def test_run_skips_cache_storage_when_form_data_is_none():
    """When form_data is None, run() does not write to the cache."""
    command = _make_command(form_data=None)

    with (
        patch("superset.commands.explore.form_data.create.check_access"),
        patch("superset.commands.explore.form_data.create.cache_key"),
        patch(
            "superset.commands.explore.form_data.create.cache_manager"
        ) as mock_cache_manager,
        patch(
            "superset.commands.explore.form_data.create.random_key",
            return_value="rk",
        ),
        patch("superset.commands.explore.form_data.create.get_user_id"),
        patch.object(command, "_get_session_id", return_value="sid"),
    ):
        mock_cache_manager.explore_form_data_cache.get.return_value = None

        result = command.run()

        mock_cache_manager.explore_form_data_cache.set.assert_not_called()
        assert result == "rk"


def test_run_raises_on_sqlalchemy_error():
    """SQLAlchemyError during run() is wrapped in TemporaryCacheCreateFailedError."""
    command = _make_command()

    with (
        patch(
            "superset.commands.explore.form_data.create.check_access",
            side_effect=SQLAlchemyError("db error"),
        ),
        patch.object(command, "_get_session_id", return_value="sid"),
    ):
        with pytest.raises(TemporaryCacheCreateFailedError):
            command.run()


def test_validate_accepts_valid_json():
    """validate() succeeds silently for valid JSON form_data."""
    command = _make_command(form_data='{"valid": true}')
    command.validate()  # should not raise


def test_validate_raises_on_invalid_json():
    """validate() raises ValidationError for malformed JSON."""
    command = _make_command(form_data="{not valid json}")
    with pytest.raises(ValidationError):
        command.validate()


def test_validate_skips_when_no_form_data():
    """validate() does nothing when form_data is None."""
    command = _make_command(form_data=None)
    command.validate()  # should not raise
