output "api_url" {
  value       = aws_apigatewayv2_stage.default.invoke_url
  description = "Signed AWS_IAM requests only; not a publicly accessible API."
}

output "snapshot_bucket" {
  value = aws_s3_bucket.snapshot.id
}

output "snapshot_key" {
  value = var.snapshot_key
}

output "lambda_function" {
  value = aws_lambda_function.query.function_name
}
