output "base_url" {
  value = "http://${aws_lb.main.dns_name}"
}

output "swagger_url" {
  value = "http://${aws_lb.main.dns_name}/docs"
}

output "ecr_repository_url" {
  value = aws_ecr_repository.app.repository_url
}

output "ecs_cluster_name" {
  value = aws_ecs_cluster.main.name
}

output "log_group_name" {
  value = aws_cloudwatch_log_group.app.name
}

output "sqs_queue_url" {
  value = aws_sqs_queue.events.url
}

output "sqs_dlq_url" {
  value = aws_sqs_queue.dlq.url
}

output "rds_endpoint" {
  value = aws_db_instance.main.address
}

output "dashboard_url" {
  value = "https://${var.aws_region}.console.aws.amazon.com/cloudwatch/home?region=${var.aws_region}#dashboards:name=${aws_cloudwatch_dashboard.main.dashboard_name}"
}

# Print with:  terraform output -raw admin_api_key
output "admin_api_key" {
  value     = random_password.admin.result
  sensitive = true
}
