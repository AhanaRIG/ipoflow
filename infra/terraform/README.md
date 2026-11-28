# Terraform: IPOFlow on AWS

Creates a small but real environment: VPC, ALB, ECS Fargate (API, publisher, worker), RDS PostgreSQL,
SQS + DLQ, ECR, IAM roles, SSM secrets, CloudWatch dashboard and alarms, SNS alerts, auto scaling
and a budget alert.

> Written without access to `terraform` or AWS, so it is **not validated**. Run `terraform fmt` and
> `terraform validate` first and fix what they report (paste errors to me if stuck).

Follow the step-by-step runbook in [`docs/aws-deploy.md`](../../docs/aws-deploy.md).
In short: `init` -> `apply -target` ECR -> push image -> `apply` -> demo + screenshots -> **`destroy`**.

| File | What it defines |
|---|---|
| `network.tf` | VPC, 2 public + 2 private subnets, internet gateway, route tables (no NAT gateway) |
| `security.tf` | Security groups: internet -> ALB -> app -> database |
| `alb.tf` | Application Load Balancer, target group, health check on `/health` |
| `ecs.tf` | Cluster, 3 task definitions and services (api, publisher, worker) |
| `autoscaling.tf` | CPU target-tracking scaling for the API |
| `rds.tf` | PostgreSQL 16 single-AZ in private subnets |
| `sqs.tf` | Events queue + dead-letter queue |
| `ecr.tf` | Image repository |
| `iam.tf` | Execution role + separate least-privilege task roles |
| `ssm.tf` | Generated secrets stored as SecureString parameters |
| `monitoring.tf` | Log group, SNS alerts, 5 alarms, dashboard |
| `budget.tf` | Monthly budget with email alert |
| `outputs.tf` | URLs and names you need for the demo |
