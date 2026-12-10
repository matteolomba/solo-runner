import importlib.util
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location(
    "laptop_install", Path(__file__).parent.parent / "deploy" / "laptop" / "install.py"
)
install = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(install)


def base_cfg(**over):
    cfg = {
        "target": "/opt/solo-runner",
        "user": "gh-runner",
        "uid": 1001,
        "image": "solo-runner:laptop",
        "prefix": "lomba-laptop",
        "labels": ["laptop"],
        "repos": [],
        "state_variable": "LAPTOP_STATE",
        "state_variable_interval": 300,
        "heartbeat_url": "",
        "docker_repos": [],
        "cpus": "12",
        "memory": "10g",
        "toolcache": True,
        "cred_mode": "pat",
        "app_id": "",
        "app_installation_id": "",
        "docker_gid": "988",
        "docker_bin": "/usr/bin/docker",
    }
    cfg.update(over)
    return cfg


def test_parse_repos():
    assert install.parse_repos("auto") == []
    assert install.parse_repos("") == []
    assert install.parse_repos("me/a, me/b  me/a") == ["me/a", "me/b"]
    with pytest.raises(install.InstallError, match="owner/name"):
        install.parse_repos("just-a-name")


def test_parse_labels_and_limits():
    assert install.parse_labels("laptop,gpu") == ["laptop", "gpu"]
    with pytest.raises(install.InstallError):
        install.parse_labels("")
    assert install.validate_limits("12", "10G") == ("12", "10g")
    for cpus, memory in (("0", "10g"), ("two", "10g"), ("2", "lots")):
        with pytest.raises(install.InstallError):
            install.validate_limits(cpus, memory)


def test_validate_state_variable():
    assert install.validate_state_variable("LAPTOP_STATE") == "LAPTOP_STATE"
    assert install.validate_state_variable("") == ""
    for bad in ("GITHUB_STATE", "LAPTOP-STATE", "1ABC"):
        with pytest.raises(install.InstallError):
            install.validate_state_variable(bad)


def test_render_config_yaml():
    assert "repos: {}" in install.render_config_yaml([])
    rendered = install.render_config_yaml(["me/needs-docker"])
    assert "me/needs-docker:" in rendered and "job_docker: host" in rendered


def test_render_env_has_no_secret_value():
    env = install.render_env(base_cfg())
    assert "GITHUB_TOKEN_FILE=/run/secrets/token" in env
    assert "STATE_VARIABLE=LAPTOP_STATE" in env
    assert "REPOS=auto" in env
    app_env = install.render_env(base_cfg(cred_mode="app", app_id="42", app_installation_id="7"))
    assert "GITHUB_APP_ID=42" in app_env and "GITHUB_APP_INSTALLATION_ID=7" in app_env
    assert "GITHUB_TOKEN_FILE" not in app_env


def test_render_compose_mounts():
    compose = install.render_compose(base_cfg())
    assert "image: solo-runner:laptop" in compose
    assert "/var/run/docker.sock:/var/run/docker.sock" in compose
    assert "/opt/solo-runner/work:/opt/solo-runner/work" in compose
    assert "./secrets/token:/run/secrets/token:ro" in compose
    assert "toolcache:/opt/hostedtoolcache" in compose
    app_compose = install.render_compose(base_cfg(cred_mode="app"))
    assert "./secrets/app.pem:/run/secrets/app.pem:ro" in app_compose


def test_dry_run_prints_plan_and_changes_nothing(capsys):
    assert install.main(["--dry-run", "--yes"]) == 0
    out = capsys.readouterr().out
    assert "dry-run: nothing was changed" in out
    assert "solo-runner:" in out  # the compose service
    assert "STATE_VARIABLE=LAPTOP_STATE" in out


def test_main_rejects_invalid_repos(capsys):
    assert install.main(["--dry-run", "--yes", "--repos", "bogus"]) == 2
    assert "owner/name" in capsys.readouterr().err
