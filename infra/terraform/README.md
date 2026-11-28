# Terraform (starter)

Only the cheap, near-free pieces so far: SQS queue + DLQ, an ECR repository, a budget alert.
Networking (VPC, ALB), ECS and RDS come later, as separate files, one at a time.

> These files were written without access to `terraform`, so they are **not validated yet**.
> Run `terraform init && terraform validate` first and fix anything it reports.

```bash
cd infra/terraform
terraform init
terraform validate
terraform plan -var alert_email=you@example.com     # free - changes nothing
terraform apply -var alert_email=you@example.com    # only when you mean to
terraform destroy -var alert_email=you@example.com  # always end a session with this
```

Plan: validate and plan as often as you like; apply only for short sessions; destroy afterwards.
