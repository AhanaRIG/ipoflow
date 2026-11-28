# AWS evidence

Save screenshots and results here with these names, then link them from the main README.
**Before saving, blur or crop:** your AWS account id, email address, access keys, the admin key,
and anything from `terraform output admin_api_key`.

| File | What to capture |
|---|---|
| `01-terraform-apply.png` | End of `terraform apply` ("Apply complete! Resources: N added") |
| `02-vpc-subnets.png` | VPC console: subnets and route tables |
| `03-ecs-services.png` | ECS cluster `ipoflow-dev` with 3 services running |
| `04-alb-targets-healthy.png` | Target group with healthy targets |
| `05-rds-available.png` | RDS instance status "Available" (single-AZ, not public) |
| `06-sqs-queues.png` | The events queue and the DLQ |
| `07-ecr-image.png` | ECR repository with the pushed image |
| `08-swagger-apply.png` | Swagger on the ALB address: apply returns 201 |
| `09-idempotent-replay.png` | Same Idempotency-Key returns 200 and the same id |
| `10-audit-trail.png` | Audit trail for one application |
| `11-cloudwatch-dashboard-load.png` | Dashboard DURING the load test |
| `12-autoscaling-or-tasks.png` | API task count rising (if it scaled out) |
| `13-locust-report.png` | Locust statistics: users, requests/s, P95/P99, failures |
| `14-alarms.png` | CloudWatch alarms page |
| `15-cleanup-verified.png` | CLI output showing no ECS clusters, RDS, ALB, NAT left |
| `locust-results/` | The CSV files from the run |

Screen recording: record the demo (Win + G on Windows, or OBS), upload as an unlisted YouTube video
or a GitHub release asset, and link it in the README. Do not commit large video files to the repo.
