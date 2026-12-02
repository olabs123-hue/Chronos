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
CloudWatch Logs (7 days) + CloudWatch request/latency dashboard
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
python -m pytest -q tests/test_aws_demo_handler.py
bash aws_demo/build_lambda.sh
```

After deploying and verifying costs, read-only protections and auth, measure
p50/p95 under a specified workload and include the request count, region,
memory size and cold/warm scope. **Only then** add deployed AWS skills, a
CloudWatch screenshot or real latency numbers to the CV.
