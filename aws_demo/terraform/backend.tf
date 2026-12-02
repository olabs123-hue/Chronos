// Deployment workflow passes pre-created S3 bucket and lockfile settings at init.
// For local format/validate without state backend, use: terraform init -backend=false
terraform {
  backend "s3" {}
}
