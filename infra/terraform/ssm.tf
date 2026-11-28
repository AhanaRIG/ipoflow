# Secrets live in SSM Parameter Store (SecureString, free tier) and are injected into the
# containers by ECS at start-up. They never appear in the image, the repo or the task definition.
# Secrets Manager is the usual upgrade if you want automatic rotation.

resource "random_password" "jwt" {
  length  = 48
  special = false
}

resource "random_password" "admin" {
  length  = 32
  special = false
}

resource "random_password" "webhook" {
  length  = 40
  special = false
}

resource "aws_ssm_parameter" "database_url" {
  name  = "/${var.project}/${var.environment}/database_url"
  type  = "SecureString"
  value = "postgresql+psycopg://${aws_db_instance.main.username}:${random_password.db.result}@${aws_db_instance.main.address}:5432/${aws_db_instance.main.db_name}"
}

resource "aws_ssm_parameter" "jwt_secret" {
  name  = "/${var.project}/${var.environment}/jwt_secret"
  type  = "SecureString"
  value = random_password.jwt.result
}

resource "aws_ssm_parameter" "admin_api_key" {
  name  = "/${var.project}/${var.environment}/admin_api_key"
  type  = "SecureString"
  value = random_password.admin.result
}

resource "aws_ssm_parameter" "webhook_secret" {
  name  = "/${var.project}/${var.environment}/provider_webhook_secret"
  type  = "SecureString"
  value = random_password.webhook.result
}
