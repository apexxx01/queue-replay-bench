"""Provision an isolated environment inside the pinned Flagsmith container."""
import json
import os
from dataclasses import asdict
from pathlib import Path
import subprocess
import sys
import uuid

import django
django.setup()

from django.utils import timezone
from core.dataclasses import AuthorData
from environments.models import Environment
from experimentation.dataclasses import RolloutSpec
from experimentation.models import Experiment, ExperimentMetric, ExperimentStatus, Metric, WarehouseConnection
from experimentation.services import apply_experiment_rollout, compute_results_summary, transition_experiment_status
from features.feature_types import MULTIVARIATE
from features.models import Feature
from features.multivariate.models import MultivariateFeatureOption
from features.value_types import STRING
from organisations.models import Organisation, OrganisationRole
from projects.models import Project
from users.models import FFAdminUser

if os.environ.get("QUEUE_BENCH_DISPOSABLE") != "1":
    raise RuntimeError("Use the bundled isolated Compose project for this provisioning script.")
run_id = uuid.uuid4().hex[:12]
operator, new = FFAdminUser.objects.get_or_create(email="bench@localhost.invalid")
if new:
    operator.set_unusable_password()
    operator.save()
org=Organisation.objects.create(name=f"Queue Bench {run_id}")
operator.add_organisation(org,role=OrganisationRole.ADMIN)
project=Project.objects.create(name="Webhook replay",organisation=org)
env=Environment.objects.create(project=project,name="Bench")
WarehouseConnection.objects.create(environment=env,name="Local receipt warehouse",warehouse_type="postgres",status="connected",config={"source":"flagsmith_database"})
flag=Feature.objects.create(project=project,name="queue_policy",type=MULTIVARIATE,initial_value="control",default_enabled=True)
variant=MultivariateFeatureOption.objects.create(feature=flag,key="ready",type=STRING,string_value="ready",default_percentage_allocation=0)
metric=Metric.objects.create(environment=env,name="Within budget",aggregation="occurrence",direction="up",definition={"version":1,"event":"within_budget"})
exp=Experiment.objects.create(environment=env,feature=flag,name="Deliver by tick 15",hypothesis="Ready-first increases the share of episodes delivering ten messages by tick 15.")
ExperimentMetric.objects.create(experiment=exp,metric=metric,expected_direction="increase")
apply_experiment_rollout(exp,RolloutSpec(enabled=True,rollout_percentage=100,feature_state_value="control",value_type="string",variants=[{"id":variant.pk,"weight":50.0}],author=AuthorData(user=operator)))
transition_experiment_status(exp,ExperimentStatus.RUNNING,operator)
session_dir=Path("/tmp/queue-bench")/run_id
session_dir.mkdir(parents=True)
settings=dict(os.environ, FLAGSMITH_ENVIRONMENT_KEY=env.api_key, FLAGSMITH_API_URL="http://127.0.0.1:8000/api/v1/", FLAGSMITH_EVENTS_URL="http://127.0.0.1:8000/api/")
subprocess.run([sys.executable,"/bench/replay.py","--output",str(session_dir/"episodes.json")],env=settings,check=True)
exp.refresh_from_db()
summary=compute_results_summary(exp,window_start=exp.started_at,window_end=timezone.now())
(session_dir/"flagsmith.json").write_text(json.dumps(asdict(summary),default=str,indent=2))
subprocess.run([sys.executable,"/bench/verify.py","--evidence",str(session_dir)],check=True)
Path("/tmp/queue-bench-latest").write_text(str(session_dir))
print("Rehearsal evidence verified. This fresh experiment remains open for inspection.")
