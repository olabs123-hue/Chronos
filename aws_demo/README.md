# Chronos AWS demo — opt-in, IAM-protected, fictional data only

**Not deployed.** This is a deployment blueprint and offline-testable handler,
not evidence that Chronos is hosted on AWS. No live endpoint or cloud latency
benchmark is claimed.

The original `chronos.api` FastAPI console remains **localhost-only** and
must not be exposed to the public. This example uses an isolated Lambda
handler, imports Chronos's existing indexed `QueryEngine`, and reads a
**private, fictional** SQLite snapshot from S3. It does not ingest SEC EDGAR
or expose raw SEC data.

## Architecture

```text
Signed client (IAM/SigV4)
    |
    v
API Gateway HTTP API (GET /health, GET /query; AWS_IAM for BOTH)
    |
    v
Lambda Python 3.12 + Chronos QueryEngine -- GetObject --> Private S3 bucket
    |                                                 (fictional SQLite)
    v
CloudWatch Logs (7 days) + CloudWatch p50/p95 latency and request-count dashboard
```

The source snapshot is copied to Lambda `/tmp`, so SQL schema initialization
does not write back to S3. Only AWS identities explicitly allowed to execute
the API route may call it. No public HTML dashboard is deployed.

## Before any deployment

1. Check AWS region prices, eligible free-tier credits, account quotas and
   expected bill. Free-tier eligibility varies and **zero cost is not promised**.
   Set a **$5 AWS budget alert** yourself (alerts are notifications, not spending caps). The S3 bucket is intentionally disposable and uses `force_destroy = true`: `terraform destroy` will irreversibly delete its object versions, so upload fictional data only.
2. Install Terraform, AWS CLI and Python 3.12. Configure an AWS account
   with least-privilege access; do not commit AWS keys.
3. Create a **fictional** snapshot locally:

   ```bash
   python -m pip install -e '.[dev,api]'
   python -m chronos.demo_seed --db chronos-demo.sqlite3
   bash aws_demo/build_lambda.sh
   terraform -chdir=aws_demo/terraform init -backend=false
   terraform -chdir=aws_demo/terraform fmt -check -recursive
   terraform -chdir=aws_demo/terraform validate
   terraform -chdir=aws_demo/terraform plan
   ```

4. For a **local, one-off demo**, review the plan and estimated costs before explicitly running
   `terraform -chdir=aws_demo/terraform apply`. Keep the same local Terraform state
   file until teardown. The S3 backend in this repository is configured for the
   separate GitHub Actions remote deployment; do not combine local and remote
   state without a deliberate migration.
5. Upload the fictional snapshot to the *private* bucket reported by
   `terraform output -raw snapshot_bucket`:

   ```bash
   aws s3 cp chronos-demo.sqlite3 \
     "s3://$(terraform -chdir=aws_demo/terraform output -raw snapshot_bucket)/fictional/chronos-demo.sqlite3"
   ```

   The Lambda will return an error for /query until the snapshot exists.
6. The API requires IAM SigV4 signatures. Grant `execute-api:Invoke` only
   to specific authorized clients on the appropriate API ARN; that
   grant is **not** created by the Terraform. Verify that unsigned calls
   are rejected. Query for example:
   `eps(AAPL).as_of("2024-03-03")`.


## Benchmark signed requests and collect evidence

**Do this only after configuring a $5 AWS Budget alert** under Billing and
Cost Management → Budgets. An alert is not a spend cap. Check your account's
actual usage and rates first.

The demo API is **IAM-protected**. Grant your testing AWS identity
`execute-api:Invoke` only for the demo's GET /query and GET /health
execution ARNs. These are *client* permissions, separate from the Lambda's
S3 read role. Configure an AWS CLI SSO profile or short-lived credentials
on your laptop; never put AWS credentials in the repository.

After a successful reviewed `terraform apply` and upload of the fictional
SQLite snapshot, run this from the repository root:

```bash
aws sts get-caller-identity
python -m pip install botocore
python aws_demo/benchmark_signed.py \
  --url "$(terraform -chdir=aws_demo/terraform output -raw api_url)" \
  --region eu-west-1 --requests 200 --interval 1.1 \
  --output aws-demo-results.json
```

The script uses SigV4 signing and sequential requests at approximately
1.1-second intervals to respect the demo's one-request-per-second throttle.
It verifies HTTP 200 and the fictional `AAPL=2.00` result on *every*
request, exits nonzero on failures, and writes a JSON report.

The JSON p50/p95 numbers are **client-observed round-trip** latency over
correct responses. Do not claim performance if any requests failed.

Open **CloudWatch → Dashboards → chronos-demo-ACCOUNT_ID-request-metrics**,
choose the benchmark window, and screenshot the API Gateway **p50, p95,
and Count** widgets. CloudWatch captures API-side metrics, which can differ
from client round-trip timings. Each CloudWatch 60-second bucket is a
separate observation; do **not** label its p95 as a p95 over all 200
requests. The JSON report covers the complete sample.

Only after verifying the deployment should you record:
deployment date, region, Lambda memory (256 MB), request count,
success count, p50/p95 values, evidence screenshot, and the actual
teardown date. Cold/warm starts are **not classified** by the script.
Check screenshots and JSON for identifying or confidential information
before committing them.

## Tear down your demo

After collecting evidence, from the same working directory and Terraform state
used for creation, run:

```bash
terraform -chdir=aws_demo/terraform destroy
```

Carefully review the destroy plan. This removes the **entire fictional-data S3
bucket including all object versions**, along with managed Lambda, API Gateway,
and other demo resources. A separate Terraform remote-state bucket, if created,
remains outside this stack and must be managed separately. Confirm the resources
and AWS billing dashboard afterward: **destroy does not guarantee a zero bill**
for prior usage, delayed charges, or separately created services.

## GitHub Actions deployment (disabled unless explicitly triggered)

The static-check workflow runs on pull requests/pushes but creates **no AWS
resources**. A separate `workflow_dispatch` action only runs when you
manually enter `DEPLOY`. It requires the protected `aws-chronos` GitHub
Environment, a deployment role ARN in `CHRONOS_AWS_DEPLOY_ROLE_ARN`,
and an **existing, separately secured Terraform state S3 bucket**
in `CHRONOS_TF_STATE_BUCKET`. The workflow uses S3 native lockfiles. Protect that environment with approvals.

The IAM role must trust GitHub's OIDC provider *only* for this repository and
environment (`repo:olabs123-hue/Chronos:environment:aws-chronos`),
with audience `sts.amazonaws.com`. Give it narrowly scoped infrastructure
permissions. Do not add static AWS credentials.

**Before enabling the manual workflow:** provision the separate state bucket
with encryption, blocked public access, versioning and tight IAM permissions.
Create the GitHub environment with required reviewers, set the two variables,
and restrict the OIDC role to that environment. The remote state bucket is not
created by this stack (to avoid bootstrapping state with itself). Never run
this workflow until that setup is complete. The local `-backend=false` example
uses local state only and must not be mixed with remote deployments.

## Tests and CV claims

```bash
python -m pytest -q tests/test_aws_demo_handler.py tests/test_aws_demo_benchmark.py
bash aws_demo/build_lambda.sh
```

After deploying and verifying costs, read-only protections and auth, measure
p50/p95 under a specified workload and include the request count, region,
memory size and cold/warm scope. **Only then** add deployed AWS skills, a
CloudWatch screenshot or real latency numbers to the CV. After tearing down the infrastructure, say **previously deployed and benchmarked**, not **currently hosted**.
