from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

pytestmark = pytest.mark.unit

_REPO_ROOT = Path(__file__).resolve().parents[2]
_RENDER_KEY = "a" * 43 + "="
_CHART_DIR = _REPO_ROOT / "deploy" / "helm" / "codex-lb"
_DEPENDENCY_BUILD_COMPLETE = False


def _ensure_chart_dependencies() -> None:
    global _DEPENDENCY_BUILD_COMPLETE
    if _DEPENDENCY_BUILD_COMPLETE:
        return

    if shutil.which("helm") is None:
        pytest.skip("helm is required for chart rendering tests")

    subprocess.run(
        ["helm", "dependency", "build", str(_CHART_DIR)],
        cwd=_REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    _DEPENDENCY_BUILD_COMPLETE = True


def _helm_template(*args: str) -> str:
    if shutil.which("helm") is None:
        pytest.skip("helm is required for chart rendering tests")
    _ensure_chart_dependencies()
    completed = subprocess.run(
        ["helm", "template", "codex-lb", str(_CHART_DIR), "--set-string", f"auth.encryptionKey={_RENDER_KEY}", *args],
        cwd=_REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    return completed.stdout


def _helm_template_failure(*args: str) -> subprocess.CalledProcessError:
    if shutil.which("helm") is None:
        pytest.skip("helm is required for chart rendering tests")
    _ensure_chart_dependencies()
    with pytest.raises(subprocess.CalledProcessError) as exc_info:
        subprocess.run(
            [
                "helm",
                "template",
                "codex-lb",
                str(_CHART_DIR),
                "--set-string",
                f"auth.encryptionKey={_RENDER_KEY}",
                *args,
            ],
            cwd=_REPO_ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
    return exc_info.value


def _helm_documents(rendered: str) -> list[dict]:
    return [document for document in yaml.safe_load_all(rendered) if document]


def _smoke_install_command(script: str, log_message: str) -> str:
    lines = script.splitlines()
    start = next(index for index, line in enumerate(lines) if f'log_step "{log_message}"' in line)
    command_start = next(
        index for index in range(start + 1, len(lines)) if re.match(r"\s*helm upgrade --install\b", lines[index])
    )
    command_lines = []
    for line in lines[command_start:]:
        command_lines.append(line.strip())
        if not line.rstrip().endswith("\\"):
            break
    return " ".join(command_lines).replace("\\", " ")


def _command_sets_value(command: str, value: str) -> bool:
    return re.search(rf"(?:^|\s)--set(?:\s+|=){re.escape(value)}(?:\s|$)", command) is not None


def _deployment_annotation(rendered: str, key: str) -> str:
    pattern = re.compile(rf"{re.escape(key)}: ([^\n]+)")
    match = pattern.search(rendered)
    assert match is not None, f"annotation {key} not found"
    return match.group(1).strip().strip('"')


def test_external_secrets_install_uses_startup_migration_and_skips_pre_install_hook() -> None:
    rendered = _helm_template(
        "--set",
        "externalSecrets.enabled=true",
        "--set",
        "externalSecrets.secretStoreRef.name=test-store",
        "--set",
        "migration.enabled=true",
    )

    assert 'CODEX_LB_DATABASE_MIGRATE_ON_STARTUP: "false"' in rendered
    assert '"helm.sh/hook": "post-install,pre-upgrade"' in rendered
    assert '"helm.sh/hook": "pre-install,pre-upgrade"' not in rendered


def test_external_secrets_upgrade_keeps_startup_migration_disabled_and_runs_hook() -> None:
    rendered = _helm_template(
        "--is-upgrade",
        "--set",
        "externalSecrets.enabled=true",
        "--set",
        "externalSecrets.secretStoreRef.name=test-store",
        "--set",
        "migration.enabled=true",
    )

    assert 'CODEX_LB_DATABASE_MIGRATE_ON_STARTUP: "false"' in rendered
    assert '"helm.sh/hook": "post-install,pre-upgrade"' in rendered


def test_external_secret_uses_v1_api_and_default_json_properties() -> None:
    rendered = _helm_template(
        "--show-only",
        "templates/externalsecret.yaml",
        "--set",
        "externalSecrets.enabled=true",
        "--set",
        "externalSecrets.secretStoreRef.name=test-store",
    )

    (external_secret,) = _helm_documents(rendered)
    assert external_secret["apiVersion"] == "external-secrets.io/v1"
    assert external_secret["spec"]["data"] == [
        {
            "secretKey": "database-url",
            "remoteRef": {"key": "codex-lb", "property": "database-url"},
        },
        {
            "secretKey": "encryption-key",
            "remoteRef": {"key": "codex-lb", "property": "encryption-key"},
        },
    ]


def test_external_secret_supports_individual_remote_secret_keys() -> None:
    rendered = _helm_template(
        "--show-only",
        "templates/externalsecret.yaml",
        "--set",
        "externalSecrets.enabled=true",
        "--set",
        "externalSecrets.secretStoreRef.name=infisical",
        "--set-string",
        "externalSecrets.remoteRefs.databaseUrl.key=/apps/codex-lb/DATABASE_URL",
        "--set",
        "externalSecrets.remoteRefs.databaseUrl.property=",
        "--set-string",
        "externalSecrets.remoteRefs.encryptionKey.key=/apps/codex-lb/ENCRYPTION_KEY",
        "--set",
        "externalSecrets.remoteRefs.encryptionKey.property=",
    )

    (external_secret,) = _helm_documents(rendered)
    assert external_secret["spec"]["data"] == [
        {
            "secretKey": "database-url",
            "remoteRef": {"key": "/apps/codex-lb/DATABASE_URL"},
        },
        {
            "secretKey": "encryption-key",
            "remoteRef": {"key": "/apps/codex-lb/ENCRYPTION_KEY"},
        },
    ]


def test_external_secret_nulled_remote_refs_render_default_layout() -> None:
    rendered = _helm_template(
        "--show-only",
        "templates/externalsecret.yaml",
        "--set",
        "externalSecrets.enabled=true",
        "--set",
        "externalSecrets.secretStoreRef.name=test-store",
        "--set",
        "externalSecrets.remoteRefs=null",
    )

    (external_secret,) = _helm_documents(rendered)
    assert external_secret["spec"]["data"] == [
        {
            "secretKey": "database-url",
            "remoteRef": {"key": "codex-lb", "property": "database-url"},
        },
        {
            "secretKey": "encryption-key",
            "remoteRef": {"key": "codex-lb", "property": "encryption-key"},
        },
    ]


def test_upgrade_renders_no_legacy_deployment_migration_hooks() -> None:
    """The pre-1.13 Deployment -> StatefulSet shim is gone; upgrades render no hook Jobs for it."""
    chart_files = {path.name for path in (_CHART_DIR / "templates").rglob("*.yaml")}
    assert "legacy-deployment-prepare-hook.yaml" not in chart_files
    assert "legacy-deployment-cleanup-hook.yaml" not in chart_files

    rendered = _helm_template("--is-upgrade")

    assert "legacy-prepare" not in rendered
    assert "legacy-cleanup" not in rendered
    assert "LEGACY_DEPLOYMENT_NAME" not in rendered
    assert "codex-lb.soju.dev/traffic: legacy" not in rendered


def test_public_service_always_selects_the_statefulset_workload_lane() -> None:
    for extra_args in ((), ("--is-upgrade",)):
        rendered = _helm_template(
            *extra_args,
            "--show-only",
            "templates/service.yaml",
        )

        (service,) = _helm_documents(rendered)
        assert service["spec"]["selector"] == {
            "app.kubernetes.io/name": "codex-lb",
            "app.kubernetes.io/instance": "codex-lb",
            "codex-lb.soju.dev/traffic": "workload",
        }


def test_removed_service_selector_mode_value_no_longer_changes_the_selector() -> None:
    """`migration.serviceSelectorMode` is gone: a stale value in an operator's values file is inert."""
    rendered = _helm_template(
        "--show-only",
        "templates/service.yaml",
        "--set",
        "migration.serviceSelectorMode=legacy",
    )

    assert "codex-lb.soju.dev/traffic: workload" in rendered
    assert "codex-lb.soju.dev/traffic: legacy" not in rendered


def test_statefulset_translates_legacy_recreate_strategy_to_rolling_update() -> None:
    rendered = _helm_template(
        "--show-only",
        "templates/deployment.yaml",
        "--set",
        "updateStrategy.type=Recreate",
    )

    assert "kind: StatefulSet" in rendered
    assert "updateStrategy:" in rendered
    assert "type: RollingUpdate" in rendered
    assert "type: Recreate" not in rendered


def test_migration_hook_job_includes_image_pull_secrets() -> None:
    rendered = _helm_template(
        "--show-only",
        "templates/hooks/migration-job.yaml",
        "--set",
        "image.pullSecrets[0]=private-registry",
    )

    assert "imagePullSecrets:" in rendered
    assert "name: private-registry" in rendered


def test_chart_managed_secret_uses_post_install_hook_path() -> None:
    rendered = _helm_template(
        "--set",
        "postgresql.enabled=false",
        "--set",
        "externalSecrets.enabled=false",
        "--set",
        "externalDatabase.url=postgresql+asyncpg://user:pass@db.example.com:5432/codexlb",
        "--set",
        "migration.enabled=true",
    )

    assert 'CODEX_LB_DATABASE_MIGRATE_ON_STARTUP: "false"' in rendered
    assert '"helm.sh/hook": "post-install,pre-upgrade"' in rendered
    assert "serviceAccountName: default" in rendered


def test_direct_external_database_install_uses_post_install_hook_path() -> None:
    rendered = _helm_template(
        "--set",
        "postgresql.enabled=false",
        "--set",
        "externalDatabase.url=postgresql+asyncpg://user:pass@db.example.com:5432/codexlb",
        "--set",
        "migration.enabled=true",
    )

    assert '"helm.sh/hook": "post-install,pre-upgrade"' in rendered
    assert "serviceAccountName: default" in rendered


def test_bundled_mode_overlay_enables_startup_migration_and_skips_schema_gate() -> None:
    rendered = _helm_template(
        "-f",
        str(_CHART_DIR / "values-bundled.yaml"),
        "--set",
        "postgresql.auth.password=local-password",
    )

    assert 'CODEX_LB_DATABASE_MIGRATE_ON_STARTUP: "true"' in rendered
    assert "name: wait-for-schema-head" not in rendered
    assert "name: wait-for-database" in rendered
    assert '"helm.sh/hook": "pre-upgrade"' in rendered


def test_existing_secret_install_keeps_pre_install_hook_path() -> None:
    rendered = _helm_template(
        "--set",
        "postgresql.enabled=false",
        "--set",
        "auth.existingSecret=codex-lb-secrets",
        "--set",
        "externalDatabase.url=postgresql+asyncpg://user:pass@db.example.com:5432/codexlb",
        "--set",
        "migration.enabled=true",
    )

    assert 'CODEX_LB_DATABASE_MIGRATE_ON_STARTUP: "false"' in rendered
    assert '"helm.sh/hook": "pre-install,pre-upgrade"' in rendered
    assert "serviceAccountName: default" in rendered


def test_external_database_existing_secret_install_keeps_pre_install_hook_path() -> None:
    rendered = _helm_template(
        "--set",
        "postgresql.enabled=false",
        "--set",
        "externalDatabase.existingSecret=external-db-secret",
        "--set",
        "auth.existingSecret=codex-lb-secrets",
        "--set",
        "migration.enabled=true",
    )

    assert '"helm.sh/hook": "pre-install,pre-upgrade"' in rendered


def test_external_db_mode_overlay_renders_schema_gate_init_container() -> None:
    rendered = _helm_template(
        "-f",
        str(_CHART_DIR / "values-external-db.yaml"),
        "--show-only",
        "templates/deployment.yaml",
        "--set",
        "externalDatabase.url=postgresql+asyncpg://user:pass@db.example.com:5432/codexlb",
    )

    assert "name: wait-for-schema-head" in rendered
    assert "wait-for-head" in rendered


def test_deployment_prestop_starts_and_polls_local_drain() -> None:
    rendered = _helm_template(
        "--show-only",
        "templates/deployment.yaml",
        "--set",
        "service.port=3456",
    )

    assert "http://127.0.0.1:3456" in rendered
    assert "-m" in rendered
    assert "app.core.prestop" in rendered
    assert "--routing-dwell-seconds" in rendered
    assert '"15"' in rendered
    assert "--drain-timeout-seconds" in rendered
    assert '"30"' in rendered


def test_deployment_rejects_routing_dwell_larger_than_drain_timeout() -> None:
    failure = _helm_template_failure(
        "--show-only",
        "templates/deployment.yaml",
        "--set",
        "preStopSleepSeconds=31",
        "--set",
        "config.shutdownDrainTimeoutSeconds=30",
        "--set",
        "terminationGracePeriodSeconds=61",
    )

    assert "shutdownDrainTimeoutSeconds must be greater than or equal to preStopSleepSeconds" in failure.stderr


def test_deployment_rejects_missing_post_drain_cleanup_buffer() -> None:
    failure = _helm_template_failure(
        "--show-only",
        "templates/deployment.yaml",
        "--set",
        "preStopSleepSeconds=15",
        "--set",
        "config.shutdownDrainTimeoutSeconds=30",
        "--set",
        "terminationGracePeriodSeconds=44",
    )

    assert "terminationGracePeriodSeconds must cover preStop start fallback" in failure.stderr
    assert "config.shutdownDrainTimeoutSeconds + 32" in failure.stderr


def test_deployment_uses_service_port_for_container_and_probes() -> None:
    rendered = _helm_template(
        "--show-only",
        "templates/deployment.yaml",
        "--set",
        "service.port=3456",
    )

    assert '- "3456"' in rendered
    assert "containerPort: 3456" in rendered


def test_deployment_anti_affinity_targets_workload_lane_only() -> None:
    rendered = _helm_template(
        "--show-only",
        "templates/deployment.yaml",
        "--set",
        "affinity.podAntiAffinity=hard",
    )

    assert "codex-lb.soju.dev/traffic: workload" in rendered
    assert "codex-lb.soju.dev/traffic: legacy" not in rendered


def test_deployment_sets_encryption_key_file_env_by_default() -> None:
    rendered = _helm_template(
        "--show-only",
        "templates/deployment.yaml",
    )

    assert "CODEX_LB_ENCRYPTION_KEY_FILE" in rendered
    assert "/var/lib/codex-lb/encryption.key" in rendered


def test_ingress_renders_dedicated_responses_ingress_with_session_hash() -> None:
    rendered = _helm_template(
        "--show-only",
        "templates/ingress.yaml",
        "--set",
        "ingress.enabled=true",
        "--set",
        "ingress.ingressClassName=nginx",
        "--set",
        "ingress.nginx.enabled=true",
        "--set-string",
        "ingress.hosts[0].host=codex-lb.localtest.me",
    )

    assert rendered.count("kind: Ingress") == 2
    assert "name: codex-lb-responses" in rendered
    assert "nginx.ingress.kubernetes.io/upstream-hash-by: $http_x_codex_session_id$http_authorization" in rendered
    assert "nginx.ingress.kubernetes.io/configuration-snippet:" not in rendered
    assert "nginx.ingress.kubernetes.io/upstream-hash-by: $http_authorization" in rendered
    assert "nginx.ingress.kubernetes.io/proxy-next-upstream: error timeout http_502 http_503 http_504" in rendered
    assert "invalid_header" in rendered
    assert 'nginx.ingress.kubernetes.io/proxy-next-upstream-tries: "2"' in rendered
    assert "path: /v1/responses" in rendered
    assert "path: /backend-api/codex/responses" in rendered


def test_gateway_api_defaults_to_catch_all_backend_rule() -> None:
    rendered = _helm_template(
        "--show-only",
        "templates/httproute.yaml",
        "--set",
        "gatewayApi.enabled=true",
    )

    (route,) = _helm_documents(rendered)
    assert route["spec"]["rules"] == [{"backendRefs": [{"name": "codex-lb", "port": 2455}]}]


def test_gateway_api_renders_ordered_path_matches_and_filters() -> None:
    rendered = _helm_template(
        "--show-only",
        "templates/httproute.yaml",
        "--set",
        "gatewayApi.enabled=true",
        "--set-string",
        "gatewayApi.rules[0].matches[0].path.type=PathPrefix",
        "--set-string",
        "gatewayApi.rules[0].matches[0].path.value=/v1",
        "--set-string",
        "gatewayApi.rules[0].matches[1].path.type=PathPrefix",
        "--set-string",
        "gatewayApi.rules[0].matches[1].path.value=/backend-api/codex",
        "--set-string",
        "gatewayApi.rules[0].matches[2].path.type=PathPrefix",
        "--set-string",
        "gatewayApi.rules[0].matches[2].path.value=/backend-api/wham",
        "--set-string",
        "gatewayApi.rules[0].matches[3].path.type=PathPrefix",
        "--set-string",
        "gatewayApi.rules[0].matches[3].path.value=/backend-api/transcribe",
        "--set-string",
        "gatewayApi.rules[0].matches[4].path.type=PathPrefix",
        "--set-string",
        "gatewayApi.rules[0].matches[4].path.value=/backend-api/files",
        "--set-string",
        "gatewayApi.rules[0].matches[5].path.type=PathPrefix",
        "--set-string",
        "gatewayApi.rules[0].matches[5].path.value=/api/codex",
        "--set-string",
        "gatewayApi.rules[1].matches[0].path.type=PathPrefix",
        "--set-string",
        "gatewayApi.rules[1].matches[0].path.value=/",
        "--set-string",
        "gatewayApi.rules[1].filters[0].type=ExtensionRef",
        "--set-string",
        "gatewayApi.rules[1].filters[0].extensionRef.group=traefik.io",
        "--set-string",
        "gatewayApi.rules[1].filters[0].extensionRef.kind=Middleware",
        "--set-string",
        "gatewayApi.rules[1].filters[0].extensionRef.name=oauth-forward-auth",
    )

    (route,) = _helm_documents(rendered)
    rules = route["spec"]["rules"]
    assert rules[0] == {
        "matches": [
            {"path": {"type": "PathPrefix", "value": "/v1"}},
            {"path": {"type": "PathPrefix", "value": "/backend-api/codex"}},
            {"path": {"type": "PathPrefix", "value": "/backend-api/wham"}},
            {"path": {"type": "PathPrefix", "value": "/backend-api/transcribe"}},
            {"path": {"type": "PathPrefix", "value": "/backend-api/files"}},
            {"path": {"type": "PathPrefix", "value": "/api/codex"}},
        ],
        "backendRefs": [{"name": "codex-lb", "port": 2455}],
    }
    assert rules[1]["matches"] == [{"path": {"type": "PathPrefix", "value": "/"}}]
    assert rules[1]["filters"] == [
        {
            "type": "ExtensionRef",
            "extensionRef": {
                "group": "traefik.io",
                "kind": "Middleware",
                "name": "oauth-forward-auth",
            },
        }
    ]
    assert rules[1]["backendRefs"] == [{"name": "codex-lb", "port": 2455}]


def test_gateway_api_can_create_application_specific_gateway() -> None:
    rendered = _helm_template(
        "--show-only",
        "templates/gateway.yaml",
        "--set",
        "gatewayApi.enabled=true",
        "--set",
        "gatewayApi.gateway.create=true",
        "--set",
        "gatewayApi.gateway.gatewayClassName=envoy",
    )

    (gateway,) = _helm_documents(rendered)
    assert gateway["apiVersion"] == "gateway.networking.k8s.io/v1"
    assert gateway["kind"] == "Gateway"
    assert gateway["metadata"]["name"] == "codex-lb"
    assert gateway["spec"]["gatewayClassName"] == "envoy"
    assert gateway["spec"]["listeners"] == [{"name": "http", "port": 80, "protocol": "HTTP"}]


def test_gateway_api_httproute_attaches_to_chart_managed_gateway() -> None:
    rendered = _helm_template(
        "--show-only",
        "templates/httproute.yaml",
        "--set",
        "gatewayApi.enabled=true",
        "--set",
        "gatewayApi.gateway.create=true",
        "--set",
        "gatewayApi.gateway.gatewayClassName=envoy",
        "--set-string",
        "gatewayApi.parentRefs[0].name=shared-gateway",
        "--set-string",
        "gatewayApi.parentRefs[0].namespace=gateway-system",
    )

    (route,) = _helm_documents(rendered)
    assert route["spec"]["parentRefs"] == [{"name": "codex-lb"}]


def test_gateway_api_gateway_supports_custom_listeners() -> None:
    rendered = _helm_template(
        "--show-only",
        "templates/gateway.yaml",
        "--set",
        "gatewayApi.enabled=true",
        "--set",
        "gatewayApi.gateway.create=true",
        "--set",
        "gatewayApi.gateway.gatewayClassName=envoy",
        "--set-string",
        "gatewayApi.gateway.listeners[0].name=https",
        "--set",
        "gatewayApi.gateway.listeners[0].port=443",
        "--set-string",
        "gatewayApi.gateway.listeners[0].protocol=HTTPS",
        "--set-string",
        "gatewayApi.gateway.listeners[0].tls.mode=Terminate",
        "--set-string",
        "gatewayApi.gateway.listeners[0].tls.certificateRefs[0].name=codex-lb-tls",
    )

    (gateway,) = _helm_documents(rendered)
    assert gateway["spec"]["listeners"] == [
        {
            "name": "https",
            "port": 443,
            "protocol": "HTTPS",
            "tls": {"mode": "Terminate", "certificateRefs": [{"name": "codex-lb-tls"}]},
        }
    ]


def test_gateway_api_gateway_requires_gateway_class_name() -> None:
    with pytest.raises(subprocess.CalledProcessError) as excinfo:
        _helm_template(
            "--set",
            "gatewayApi.enabled=true",
            "--set",
            "gatewayApi.gateway.create=true",
        )

    assert "gatewayApi.gateway.gatewayClassName" in excinfo.value.stderr


def test_gateway_api_does_not_render_gateway_by_default() -> None:
    rendered = _helm_template(
        "--set",
        "gatewayApi.enabled=true",
    )

    documents = _helm_documents(rendered)
    assert all(document.get("kind") != "Gateway" for document in documents)
    (route,) = [document for document in documents if document.get("kind") == "HTTPRoute"]
    assert route["spec"]["parentRefs"] == [{"name": "gateway", "namespace": "gateway-system"}]


def test_bundled_kind_smoke_preserves_primary_ingress_paths() -> None:
    script = (_REPO_ROOT / "scripts" / "helm-kind-smoke.sh").read_text()

    assert "--set-string 'ingress.hosts[0].host=codex-lb.localtest.me'" in script
    assert "--set-string 'ingress.hosts[0].paths[0].path=/'" in script
    assert "--set-string 'ingress.hosts[0].paths[0].pathType=Prefix'" in script
    assert 'run_bundled_migration "${release}" "${namespace}"' not in script
    assert "config.databaseMigrateOnStartup=false" not in script
    assert "--wait \\" in script


def test_helm_test_pod_uses_configurable_default_image() -> None:
    rendered = _helm_template(
        "--show-only",
        "templates/tests/test-connection.yaml",
    )

    assert "image: docker.io/library/busybox:1.37" in rendered
    assert "imagePullPolicy: IfNotPresent" in rendered


def test_helm_test_pod_image_can_be_overridden() -> None:
    rendered = _helm_template(
        "--show-only",
        "templates/tests/test-connection.yaml",
        "--set",
        "test.image.registry=ghcr.io",
        "--set",
        "test.image.repository=soju06/codex-lb",
        "--set",
        "test.image.tag=ci",
        "--set",
        "test.image.pullPolicy=Never",
    )

    assert "image: ghcr.io/soju06/codex-lb:ci" in rendered
    assert "imagePullPolicy: Never" in rendered
    assert "docker.io/library/busybox:1.37" not in rendered

    (test_pod,) = _helm_documents(rendered)
    (container,) = test_pod["spec"]["containers"]
    assert container["command"][:2] == ["sh", "-c"]
    script = container["command"][2]
    assert "if command -v python >/dev/null 2>&1; then" in script
    assert "python - <<'PY'" in script
    assert "import urllib.request" in script
    assert "urllib.request.urlopen(url, timeout=10)" in script
    assert "else" in script
    assert "wget --spider --timeout=10 http://codex-lb:2455/health || exit 1" in script
    assert "wget -qO- --timeout=10 http://codex-lb:2455/health/ready || exit 1" in script


def test_kind_smoke_overrides_helm_test_image_and_external_db_replicas() -> None:
    script = (_REPO_ROOT / "scripts" / "helm-kind-smoke.sh").read_text()
    bundled_install = _smoke_install_command(script, "installing bundled release ${release}")
    external_db_install = _smoke_install_command(script, "installing external DB release ${release}")

    assert '--set test.image.registry="${IMAGE_REGISTRY}"' in script
    assert '--set test.image.repository="${IMAGE_REPOSITORY}"' in script
    assert '--set test.image.tag="${IMAGE_TAG}"' in script
    assert "--set test.image.pullPolicy=IfNotPresent" in script
    assert _command_sets_value(external_db_install, "replicaCount=2")
    assert not _command_sets_value(bundled_install, "replicaCount=2")


def test_kind_smoke_logs_timestamped_major_steps() -> None:
    script = (_REPO_ROOT / "scripts" / "helm-kind-smoke.sh").read_text()

    assert 'date -u +"%Y-%m-%dT%H:%M:%SZ"' in script
    assert "log_step" in script
    assert 'log_step "building Helm dependencies"' in script
    assert 'log_step "installing bundled release ${release}"' in script
    assert 'log_step "installing external PostgreSQL release ${db_release}"' in script
    assert 'log_step "running helm test for ${release} in ${namespace}"' in script


def test_kind_smoke_bounds_helm_test_wait() -> None:
    script = (_REPO_ROOT / "scripts" / "helm-kind-smoke.sh").read_text()

    assert 'HELM_TEST_TIMEOUT="${HELM_TEST_TIMEOUT:-60s}"' in script
    assert (
        'helm test "${release}" --namespace "${namespace}" --kube-context "${KUBE_CONTEXT}" '
        '--timeout "${HELM_TEST_TIMEOUT}"'
    ) in script


def test_auto_advertise_bridge_url_uses_service_port() -> None:
    rendered = _helm_template(
        "--show-only",
        "templates/deployment.yaml",
        "--set",
        "service.port=3456",
    )

    assert "svc.cluster.local:3456" in rendered


def test_migration_job_image_does_not_duplicate_registry_prefix() -> None:
    rendered = _helm_template(
        "--show-only",
        "templates/hooks/migration-job.yaml",
        "--set",
        "image.registry=ghcr.io",
        "--set",
        "image.repository=soju06/codex-lb",
        "--set",
        "image.tag=local-test",
    )

    assert "ghcr.io/ghcr.io/" not in rendered
    assert "ghcr.io/soju06/codex-lb:local-test" in rendered


def test_external_secrets_mode_overlay_renders_schema_gate_init_container() -> None:
    rendered = _helm_template(
        "-f",
        str(_CHART_DIR / "values-external-secrets.yaml"),
        "--show-only",
        "templates/deployment.yaml",
        "--set",
        "externalSecrets.secretStoreRef.name=test-store",
    )

    assert "name: wait-for-schema-head" in rendered
    assert "wait-for-head" in rendered


def test_schema_gate_can_be_disabled() -> None:
    rendered = _helm_template(
        "--show-only",
        "templates/deployment.yaml",
        "--set",
        "postgresql.auth.password=local-password",
        "--set",
        "migration.schemaGate.enabled=false",
    )

    assert "name: wait-for-schema-head" not in rendered


def test_deployment_rolls_when_configmap_backed_env_changes() -> None:
    baseline = _helm_template()
    updated = _helm_template("--set", "config.logFormat=text")

    assert _deployment_annotation(baseline, "checksum/config") != _deployment_annotation(updated, "checksum/config")


def test_deployment_rolls_when_chart_managed_secret_changes() -> None:
    baseline = _helm_template()
    updated = _helm_template("--set", "postgresql.auth.password=changed-secret")

    assert _deployment_annotation(baseline, "checksum/secret") != _deployment_annotation(updated, "checksum/secret")


def test_deployment_can_enable_reloader_for_external_secret_changes() -> None:
    rendered = _helm_template(
        "--set",
        "auth.existingSecret=codex-lb-secrets",
        "--set",
        "rollout.reloader.enabled=true",
    )

    assert 'reloader.stakater.com/auto: "true"' in rendered
    assert 'configmap.reloader.stakater.com/reload: "codex-lb"' in rendered
    assert 'secret.reloader.stakater.com/reload: "codex-lb-secrets"' in rendered


def test_manual_rollout_token_changes_deployment_template() -> None:
    baseline = _helm_template("--set", "auth.existingSecret=codex-lb-secrets")
    updated = _helm_template(
        "--set",
        "auth.existingSecret=codex-lb-secrets",
        "--set",
        "rollout.manualToken=secret-rotation-2026-04-01",
    )

    assert "rollout-token" not in baseline
    assert 'rollout-token: "secret-rotation-2026-04-01"' in updated


def test_statefulset_workload_name_leaves_room_for_pod_ordinal() -> None:
    rendered = _helm_template(
        "--show-only",
        "templates/deployment.yaml",
        "--set",
        f"fullnameOverride={'a' * 63}",
    )

    match = re.search(r"kind: StatefulSet.*?metadata:\n  name: ([^\n]+)", rendered, re.DOTALL)
    assert match is not None
    workload_name = match.group(1).strip()
    assert len(workload_name) <= 52


def test_headless_service_publishes_not_ready_addresses_for_bridge_dns() -> None:
    rendered = _helm_template(
        "--show-only",
        "templates/service-headless.yaml",
    )

    assert "publishNotReadyAddresses: true" in rendered


def test_external_database_existing_secret_is_used_for_database_url_env() -> None:
    rendered = _helm_template(
        "--set",
        "postgresql.enabled=false",
        "--set",
        "externalDatabase.existingSecret=external-db-secret",
    )

    assert re.search(
        r"name: CODEX_LB_DATABASE_URL\s+valueFrom:\s+secretKeyRef:\s+name: external-db-secret\s+key: database-url",
        rendered,
        re.S,
    )


def test_chart_managed_secret_omits_database_url_when_external_database_secret_is_used() -> None:
    rendered = _helm_template(
        "--show-only",
        "templates/secret.yaml",
        "--set",
        "postgresql.enabled=false",
        "--set",
        "externalDatabase.existingSecret=external-db-secret",
    )

    assert "database-url:" not in rendered
    assert "encryption-key:" in rendered


def test_external_database_url_is_rendered_into_chart_managed_secret_when_postgresql_is_disabled() -> None:
    rendered = _helm_template(
        "--set",
        "postgresql.enabled=false",
        "--set",
        "externalDatabase.url=postgresql+asyncpg://user:pass@db.example.com:5432/codexlb",
    )

    assert 'database-url: "postgresql+asyncpg://user:pass@db.example.com:5432/codexlb"' in rendered


def test_network_policy_uses_external_database_port() -> None:
    rendered = _helm_template(
        "--set",
        "postgresql.enabled=false",
        "--set",
        "networkPolicy.enabled=true",
        "--set",
        "externalDatabase.host=db.example.test",
        "--set",
        "externalDatabase.user=codexlb",
        "--set",
        "externalDatabase.database=codexlb",
        "--set",
        "externalDatabase.port=6432",
    )

    documents = _helm_documents(rendered)
    (secret,) = [
        document
        for document in documents
        if document.get("kind") == "Secret" and document.get("metadata", {}).get("name") == "codex-lb"
    ]
    (network_policy,) = [
        document
        for document in documents
        if document.get("kind") == "NetworkPolicy" and document["metadata"]["name"] == "codex-lb"
    ]
    assert secret["stringData"]["database-url"] == "postgresql+asyncpg://codexlb@db.example.test:6432/codexlb"
    assert network_policy["spec"]["egress"][1] == {"ports": [{"port": 6432, "protocol": "TCP"}]}


def test_network_policy_uses_port_from_external_database_url() -> None:
    database_url = "postgresql+asyncpg://codexlb@db.example.test:6432/codexlb"
    rendered = _helm_template(
        "--set",
        "postgresql.enabled=false",
        "--set",
        "networkPolicy.enabled=true",
        "--set-string",
        f"externalDatabase.url={database_url}",
    )

    documents = _helm_documents(rendered)
    (secret,) = [
        document
        for document in documents
        if document.get("kind") == "Secret" and document.get("metadata", {}).get("name") == "codex-lb"
    ]
    (network_policy,) = [
        document
        for document in documents
        if document.get("kind") == "NetworkPolicy" and document["metadata"]["name"] == "codex-lb"
    ]
    assert secret["stringData"]["database-url"] == database_url
    assert network_policy["spec"]["egress"][1] == {"ports": [{"port": 6432, "protocol": "TCP"}]}


def test_network_policy_uses_default_port_for_external_database_url_without_port() -> None:
    database_url = "postgresql+asyncpg://codexlb@db.example.test/codexlb"
    rendered = _helm_template(
        "--set",
        "postgresql.enabled=false",
        "--set",
        "networkPolicy.enabled=true",
        "--set-string",
        f"externalDatabase.url={database_url}",
        "--set",
        "externalDatabase.port=6432",
    )

    documents = _helm_documents(rendered)
    (secret,) = [
        document
        for document in documents
        if document.get("kind") == "Secret" and document.get("metadata", {}).get("name") == "codex-lb"
    ]
    (network_policy,) = [
        document
        for document in documents
        if document.get("kind") == "NetworkPolicy" and document["metadata"]["name"] == "codex-lb"
    ]
    assert secret["stringData"]["database-url"] == database_url
    assert network_policy["spec"]["egress"][1] == {"ports": [{"port": 5432, "protocol": "TCP"}]}


@pytest.mark.parametrize(
    ("database_url", "expected_ports"),
    [
        ("postgresql+asyncpg://codexlb@db.example.test:5432/codexlb?port=6432", (6432,)),
        ("postgresql+asyncpg://codexlb@/codexlb?host=db.example.test:6432", (6432,)),
        ("postgresql+asyncpg://codexlb@/codexlb?host=db.example.test%3A6432", (6432,)),
        ("postgresql+asyncpg://codexlb@db.example.test:06432/codexlb", (6432,)),
        ("postgresql+asyncpg://codexlb@db.example.test/codexlb?port=%36%34%33%32", (6432,)),
        ("postgresql+asyncpg://codexlb@/codexlb?host=2001:db8::1", (5432,)),
        (
            "postgresql+asyncpg://codexlb@/codexlb?host=db1.example.test:6432&host=db2.example.test:7432",
            (6432, 7432),
        ),
        (
            "postgresql+asyncpg://codexlb@primary.example.test:6432/codexlb?host=failover.example.test",
            (6432,),
        ),
        (
            "postgresql+asyncpg://codexlb@primary.example.test:6432/codexlb?host=2001:db8::a",
            (6432,),
        ),
        (
            "postgresql+asyncpg://codexlb@primary.example.test:6432/codexlb?port=7432&port=",
            (7432,),
        ),
        (
            "postgresql+asyncpg://codexlb@primary.example.test:6432/codexlb?host=failover.example.test:7432&host=",
            (7432,),
        ),
        (
            "postgresql+asyncpg://codexlb@primary.example.test:5432/codexlb?port=%096432%09",
            (6432,),
        ),
        (
            "postgresql+asyncpg://codexlb@primary.example.test:5432/codexlb?port=6_432",
            (6432,),
        ),
        (
            "postgresql+asyncpg://codexlb@primary.example.test:6432/codexlb?host=failover.example.test:%2D1",
            (6432,),
        ),
    ],
    ids=[
        "query-port-override",
        "query-host-port",
        "encoded-query-host-port",
        "leading-zero-port",
        "encoded-query-port",
        "portless-ipv6-query-host",
        "multihost-query-ports",
        "query-host-inherits-authority-port",
        "portless-ipv6-query-host-inherits-authority-port",
        "blank-query-port-is-ignored",
        "blank-query-host-is-ignored",
        "encoded-query-port-whitespace",
        "underscored-query-port",
        "signed-query-host-suffix-is-not-a-port",
    ],
)
def test_network_policy_uses_effective_port_from_external_database_url(
    database_url: str,
    expected_ports: tuple[int, ...],
) -> None:
    rendered = _helm_template(
        "--set",
        "postgresql.enabled=false",
        "--set",
        "networkPolicy.enabled=true",
        "--set-string",
        f"externalDatabase.url={database_url}",
    )

    documents = _helm_documents(rendered)
    (secret,) = [
        document
        for document in documents
        if document.get("kind") == "Secret" and document.get("metadata", {}).get("name") == "codex-lb"
    ]
    (network_policy,) = [
        document
        for document in documents
        if document.get("kind") == "NetworkPolicy" and document["metadata"]["name"] == "codex-lb"
    ]
    assert secret["stringData"]["database-url"] == database_url
    assert network_policy["spec"]["egress"][1] == {
        "ports": [{"port": port, "protocol": "TCP"} for port in expected_ports]
    }


@pytest.mark.parametrize(
    "source_args",
    [
        ("--set", "externalDatabase.existingSecret=external-db-secret"),
        ("--set", "auth.existingSecret=app-secret"),
        (
            "--set",
            "externalSecrets.enabled=true",
            "--set",
            "externalSecrets.secretStoreRef.name=test-store",
        ),
    ],
    ids=["external-database-secret", "auth-secret", "external-secrets"],
)
def test_network_policy_ignores_inactive_external_database_url(source_args: tuple[str, ...]) -> None:
    rendered = _helm_template(
        "--set",
        "postgresql.enabled=false",
        "--set",
        "networkPolicy.enabled=true",
        "--set-string",
        "externalDatabase.url=postgresql+asyncpg://codexlb@stale.example.test:5432/codexlb",
        "--set",
        "externalDatabase.port=6432",
        *source_args,
    )

    documents = _helm_documents(rendered)
    (network_policy,) = [
        document
        for document in documents
        if document.get("kind") == "NetworkPolicy" and document["metadata"]["name"] == "codex-lb"
    ]
    assert network_policy["spec"]["egress"][1] == {"ports": [{"port": 6432, "protocol": "TCP"}]}


@pytest.mark.parametrize(
    "database_url",
    [
        "postgresql+asyncpg://codexlb@db.example.test:0/codexlb",
        "postgresql+asyncpg://codexlb@db.example.test:65536/codexlb",
        "postgresql+asyncpg://codexlb@db.example.test/codexlb?port=-1",
    ],
    ids=["zero", "above-maximum", "negative-query-port"],
)
def test_network_policy_rejects_invalid_external_database_url_port(database_url: str) -> None:
    failure = _helm_template_failure(
        "--set",
        "postgresql.enabled=false",
        "--set",
        "networkPolicy.enabled=true",
        "--set-string",
        f"externalDatabase.url={database_url}",
    )

    assert "externalDatabase.url port must be between 1 and 65535" in failure.stderr


def test_network_policy_uses_default_external_database_port() -> None:
    rendered = _helm_template(
        "--set",
        "postgresql.enabled=false",
        "--set",
        "networkPolicy.enabled=true",
        "--set",
        "externalDatabase.host=db.example.test",
        "--set",
        "externalDatabase.user=codexlb",
        "--set",
        "externalDatabase.database=codexlb",
    )

    documents = _helm_documents(rendered)
    (secret,) = [
        document
        for document in documents
        if document.get("kind") == "Secret" and document.get("metadata", {}).get("name") == "codex-lb"
    ]
    (network_policy,) = [
        document
        for document in documents
        if document.get("kind") == "NetworkPolicy" and document["metadata"]["name"] == "codex-lb"
    ]
    assert secret["stringData"]["database-url"] == "postgresql+asyncpg://codexlb@db.example.test:5432/codexlb"
    assert network_policy["spec"]["egress"][1] == {"ports": [{"port": 5432, "protocol": "TCP"}]}


def test_network_policy_keeps_bundled_postgresql_egress() -> None:
    rendered = _helm_template(
        "--set",
        "networkPolicy.enabled=true",
    )

    documents = _helm_documents(rendered)
    (network_policy,) = [
        document
        for document in documents
        if document.get("kind") == "NetworkPolicy" and document["metadata"]["name"] == "codex-lb"
    ]
    assert network_policy["spec"]["egress"][1] == {
        "to": [
            {
                "podSelector": {
                    "matchLabels": {
                        "app.kubernetes.io/name": "postgresql",
                        "app.kubernetes.io/instance": "codex-lb",
                    }
                }
            }
        ],
        "ports": [{"port": 5432, "protocol": "TCP"}],
    }


def test_network_policy_does_not_allow_http_ingress_from_all_namespaces_by_default() -> None:
    rendered = _helm_template(
        "-f",
        str(_CHART_DIR / "values-prod.yaml"),
        "--show-only",
        "templates/networkpolicy.yaml",
    )

    assert (
        "namespaceSelector: {}"
        not in rendered.split("# Allow internal bridge handoff", 1)[1].split(
            "# Allow metrics scraping from Prometheus",
            1,
        )[0]
    )


def test_network_policy_allows_internal_bridge_handoff_egress_between_pods() -> None:
    rendered = _helm_template(
        "-f",
        str(_CHART_DIR / "values-prod.yaml"),
        "--show-only",
        "templates/networkpolicy.yaml",
        "--set",
        "service.port=3456",
    )

    assert "# Allow pod-to-pod bridge owner handoff egress" in rendered
    assert "port: 3456" in rendered.split("# Allow pod-to-pod bridge owner handoff egress", 1)[1]


def test_managed_secret_requires_a_stable_key_source() -> None:
    failure = _helm_template_failure("--set-string", "auth.encryptionKey=")
    assert "auth.encryptionKey" in failure.stderr
    assert "auth.existingSecret" in failure.stderr


def test_managed_secret_and_rollout_checksum_are_stable() -> None:
    args = ("--set", "postgresql.enabled=false", "--set", "externalDatabase.host=db.example.test")
    first, second = (_helm_template(*args) for _ in range(2))
    (secret,) = [
        doc for doc in _helm_documents(first) if doc["kind"] == "Secret" and doc["metadata"]["name"] == "codex-lb"
    ]
    secret_yaml = first.split("# Source: codex-lb/templates/secret.yaml\n", 1)[1].split("---\n", 1)[0]
    # The CLI adds document separators after rendering individual templates.
    secret_yaml = secret_yaml.rstrip("\n") + "\n"
    assert hashlib.sha256(secret_yaml.encode()).hexdigest() == _deployment_annotation(first, "checksum/secret")
    assert first == second
    assert secret["stringData"]["encryption-key"] == _RENDER_KEY
    rotated = _helm_template(*args, "--set-string", "auth.encryptionKey=" + "b" * 43 + "=")
    assert _deployment_annotation(first, "checksum/secret") != _deployment_annotation(rotated, "checksum/secret")


def test_hook_credentials_and_mounts_match_release_secrets() -> None:
    args = ("--set", "postgresql.enabled=false,externalDatabase.host=db.example.test,dbInit.enabled=true")
    docs = _helm_documents(_helm_template(*args, "--set-string", "dbInit.adminPassword=admin-fixture"))
    jobs = {doc["metadata"]["name"]: doc for doc in docs if doc["kind"] == "Job"}
    secrets = {doc["metadata"]["name"]: doc for doc in docs if doc["kind"] == "Secret"}
    init = jobs["codex-lb-db-init"]
    pod = init["spec"]["template"]["spec"]
    container = pod["containers"][0]
    assert {"name": "tmp", "emptyDir": {}} in pod["volumes"]
    assert {"name": "tmp", "mountPath": "/tmp"} in container["volumeMounts"]
    assert "changeme" not in str(pod)
    assert "admin-fixture" not in str(pod)
    refs = [env["valueFrom"]["secretKeyRef"] for env in container["env"] if "valueFrom" in env]
    sourced = {secrets[ref["name"]]["stringData"][ref["key"]] for ref in refs}
    assert {"changeme", "admin-fixture"} <= sourced
    for ref in refs:
        annotations = secrets[ref["name"]]["metadata"]["annotations"]
        assert annotations["helm.sh/hook"] == "pre-install"
        assert int(annotations["helm.sh/hook-weight"]) < int(init["metadata"]["annotations"]["helm.sh/hook-weight"])
    migration = jobs["codex-lb-migrate"]
    assert migration["metadata"]["annotations"]["helm.sh/hook-delete-policy"] == "before-hook-creation,hook-succeeded"
    migrate_secret = secrets["codex-lb-migrate-db"]
    migrate_secret_annotations = migrate_secret["metadata"]["annotations"]
    assert migrate_secret_annotations["helm.sh/hook"] == migration["metadata"]["annotations"]["helm.sh/hook"]
    assert int(migrate_secret_annotations["helm.sh/hook-weight"]) < int(
        migration["metadata"]["annotations"]["helm.sh/hook-weight"]
    )
    assert migrate_secret_annotations["helm.sh/hook-delete-policy"] == "before-hook-creation,hook-succeeded"
    assert migrate_secret["stringData"]["database-url"] == secrets["codex-lb"]["stringData"]["database-url"]
    migration_pod = migration["spec"]["template"]["spec"]
    migration_env = next(
        item for item in migration_pod["containers"][0]["env"] if item["name"] == "CODEX_LB_DATABASE_URL"
    )
    assert migration_env["valueFrom"]["secretKeyRef"] == {"name": "codex-lb-migrate-db", "key": "database-url"}
    sts = next(doc for doc in docs if doc["kind"] == "StatefulSet")
    sts_pod = sts["spec"]["template"]["spec"]
    sts_env = next(item for item in sts_pod["containers"][0]["env"] if item["name"] == "CODEX_LB_DATABASE_URL")
    assert sts_env["valueFrom"]["secretKeyRef"] == {"name": "codex-lb", "key": "database-url"}
    for workload in (migration, sts):
        pod = workload["spec"]["template"]["spec"]
        volume = next(volume for volume in pod["volumes"] if volume["name"] == "encryption-key")
        assert volume["secret"]["defaultMode"] == 0o400


def test_migration_hook_stages_candidate_database_url_for_pre_upgrade() -> None:
    new_url = "postgresql+asyncpg://user:pass@new-db.example.test:5432/codexlb"
    docs = _helm_documents(
        _helm_template(
            "--is-upgrade",
            "--set",
            "postgresql.enabled=false",
            "--set-string",
            f"externalDatabase.url={new_url}",
            "--set",
            "migration.enabled=true",
        )
    )
    secrets = {doc["metadata"]["name"]: doc for doc in docs if doc["kind"] == "Secret"}
    migration = next(doc for doc in docs if doc["kind"] == "Job" and doc["metadata"]["name"] == "codex-lb-migrate")
    staged = secrets["codex-lb-migrate-db"]
    assert staged["stringData"]["database-url"] == new_url
    assert staged["metadata"]["annotations"]["helm.sh/hook"] == "post-install,pre-upgrade"
    assert int(staged["metadata"]["annotations"]["helm.sh/hook-weight"]) < int(
        migration["metadata"]["annotations"]["helm.sh/hook-weight"]
    )
    env = next(
        item
        for item in migration["spec"]["template"]["spec"]["containers"][0]["env"]
        if item["name"] == "CODEX_LB_DATABASE_URL"
    )
    assert env["valueFrom"]["secretKeyRef"] == {"name": "codex-lb-migrate-db", "key": "database-url"}

    external_docs = _helm_documents(
        _helm_template(
            "--is-upgrade",
            "--set",
            "postgresql.enabled=false",
            "--set",
            "externalDatabase.existingSecret=external-db-secret",
            "--set",
            "migration.enabled=true",
        )
    )
    assert not any(
        doc["kind"] == "Secret" and doc["metadata"]["name"] == "codex-lb-migrate-db" for doc in external_docs
    )
    external_migration = next(
        doc for doc in external_docs if doc["kind"] == "Job" and doc["metadata"]["name"] == "codex-lb-migrate"
    )
    external_env = next(
        item
        for item in external_migration["spec"]["template"]["spec"]["containers"][0]["env"]
        if item["name"] == "CODEX_LB_DATABASE_URL"
    )
    assert external_env["valueFrom"]["secretKeyRef"] == {"name": "external-db-secret", "key": "database-url"}


@pytest.mark.parametrize("field", ["name", "user"])
@pytest.mark.parametrize("candidate", ["two words", "a" * 64])
def test_db_init_requires_database_identifiers(field: str, candidate: str) -> None:
    failure = _helm_template_failure(
        "--set",
        "postgresql.enabled=false,externalDatabase.host=db.example.test,dbInit.enabled=true",
        "--set-string",
        f"dbInit.databases[0].{field}={candidate}",
        "--set-string",
        f"dbInit.databases[0].{'user' if field == 'name' else 'name'}=valid",
    )
    assert "database identifier" in failure.stderr


def test_helm_hook_templates_keep_credentials_in_secrets() -> None:
    templates = _CHART_DIR / "templates"
    db_init = (templates / "hooks/db-init-job.yaml").read_text()
    sql = db_init.partition("args:")[2].partition("env:")[0]
    assert "ON_ERROR_STOP" in sql
    assert "\\connect" not in sql
    assert ".password" not in db_init
    migration = (templates / "hooks/migration-job.yaml").read_text()
    assert 'include "codex-lb.databaseUrl" .' not in migration
    assert "randBytes" not in (templates / "secret.yaml").read_text()


@pytest.mark.parametrize("metrics", [True, False])
def test_rendered_policies_select_only_intended_workloads(metrics: bool) -> None:
    rendered = _helm_template(
        "--namespace",
        "policy-test",
        "-f",
        str(_CHART_DIR / "values-prod.yaml"),
        "--set",
        f"metrics.enabled={str(metrics).lower()},serviceAccount.automount=true,service.port=3456",
        "--set",
        "image.pullSecrets[0]=registry-secret",
    )
    docs = _helm_documents(rendered)
    by_kind = {doc["kind"]: doc for doc in docs if doc["metadata"]["name"].startswith("codex-lb")}
    sts = next(doc for doc in docs if doc["kind"] == "StatefulSet" and doc["metadata"]["name"].endswith("-workload"))
    workload = sts["spec"]["selector"]["matchLabels"]
    pod = sts["spec"]["template"]["spec"]
    assert by_kind["PodDisruptionBudget"]["spec"]["selector"]["matchLabels"] == workload
    (spread,) = pod["topologySpreadConstraints"]
    assert spread["labelSelector"]["matchLabels"] | {k: workload[k] for k in spread["matchLabelKeys"]} == workload
    assert pod["automountServiceAccountToken"] is True
    sa = next(doc for doc in docs if doc["kind"] == "ServiceAccount" and doc["metadata"]["name"] == "codex-lb")
    assert sa["automountServiceAccountToken"] is True
    test_pod = by_kind["Pod"]
    assert test_pod["spec"]["automountServiceAccountToken"] is False
    assert test_pod["spec"]["imagePullSecrets"] == [{"name": "registry-secret"}]
    policy = next(doc for doc in docs if doc["kind"] == "NetworkPolicy" and doc["metadata"]["name"] == "codex-lb")
    ingress = policy["spec"]["ingress"]
    (test_rule,) = [
        rule
        for rule in ingress
        for peer in rule["from"]
        if peer.get("podSelector", {}).get("matchLabels", {}).get("app.kubernetes.io/component") == "test"
    ]
    assert test_rule["from"][0]["podSelector"]["matchLabels"].items() <= test_pod["metadata"]["labels"].items()
    assert test_rule["ports"] == [{"port": 3456, "protocol": "TCP"}]
    assert any(p["port"] == 9090 for rule in ingress for p in rule["ports"]) is metrics
    if metrics:
        service = next(
            doc for doc in docs if doc["kind"] == "Service" and doc["metadata"]["name"] == "codex-lb-metrics"
        )
        assert service["spec"]["selector"] == workload
        for rule in by_kind["PrometheusRule"]["spec"]["groups"][0]["rules"]:
            assert 'namespace="policy-test"' in rule["expr"]


def test_bundled_database_url_preserves_credentials_and_primary_service() -> None:
    from sqlalchemy.engine import make_url

    rendered = _helm_template(
        "--show-only",
        "templates/secret.yaml",
        "--set-string",
        "postgresql.auth.username=app reader",
        "--set-string",
        "postgresql.auth.password=fixture +@:/%",
        "--set-string",
        "postgresql.fullnameOverride=primary-example",
        "--set",
        "externalDatabase.existingSecret=unused-external-db",
    )
    (secret,) = _helm_documents(rendered)
    url = make_url(secret["stringData"]["database-url"])
    assert (url.username, url.password, url.host) == ("app reader", "fixture +@:/%", "primary-example")
