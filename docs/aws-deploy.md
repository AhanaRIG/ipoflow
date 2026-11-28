# AWS deploy runbook (short session, then destroy)

Goal: deploy for real, take screenshots and a recording, then **destroy everything**.
Plan for 2-3 hours. Set a phone timer so nothing is left running overnight.

## Rules that keep the bill at zero

1. Use a limited IAM user with MFA, never the root account. Keys stay on your laptop only. Never paste them in chat or commit them.
2. Set a budget alert first (Terraform does it, but also check the Billing page once).
3. **Always finish with `terraform destroy` and the cleanup check below.**
4. Rough cost while running: about 10-20 US cents per hour (ALB, 3 small Fargate tasks, 1 small RDS). If forgotten for a month it could be tens of dollars. Check current AWS pricing for your region.
5. If a service is not allowed on your account plan, `terraform apply` will say so. Stop and ask for the EC2-based variant.

## 0. Prerequisites (once)

- AWS CLI v2, Terraform, Docker Desktop running.
- `aws configure` with your IAM user keys, region `ap-south-1`, output `json`.
- Check: `aws sts get-caller-identity` shows your account.

## 1. Initialise and check (free, creates nothing)

PowerShell, from the repo root:

```powershell
cd infra\terraform
Set-Content terraform.tfvars 'alert_email = "YOUR_EMAIL@example.com"'
terraform init
terraform fmt
terraform validate
terraform plan
```

Fix any errors from `validate` first (paste them to me if stuck). `terraform.tfvars` is git-ignored.

## 2. Create the image repository and push the image

```powershell
terraform apply -target=aws_ecr_repository.app

$ACCOUNT  = aws sts get-caller-identity --query Account --output text
$REGION   = "ap-south-1"
$REGISTRY = "$ACCOUNT.dkr.ecr.$REGION.amazonaws.com"
$REPO     = "$REGISTRY/ipoflow-dev"

aws ecr get-login-password --region $REGION | docker login --username AWS --password-stdin $REGISTRY
docker build -t "${REPO}:latest" ..\..
docker push "${REPO}:latest"
```

## 3. Create everything else

```powershell
terraform apply
```

Type `yes`. Takes about 10 minutes (the database is the slow part).
Open the email from AWS and **confirm the SNS subscription**, or you will not receive alarms.
Screenshot: the end of the apply output (`01-terraform-apply.png`).

## 4. Check it works

```powershell
$BASE = terraform output -raw base_url
curl.exe "$BASE/health"
aws ecs describe-services --cluster ipoflow-dev --services api publisher worker --query "services[].{name:serviceName,running:runningCount,desired:desiredCount}" --output table
aws logs tail /ecs/ipoflow-dev --since 15m
```

Wait until all three services show running 1 and `/health` returns `{"status":"ok"}`.
The first minutes can show 503: the API runs migrations before it starts answering.

## 5. Demo and screenshots

From the repo root with your virtual environment active:

```powershell
cd ..\..
.\.venv\Scripts\activate
$BASE = terraform -chdir=infra/terraform output -raw base_url
$KEY  = terraform -chdir=infra/terraform output -raw admin_api_key
python scripts/seed_ipo.py $BASE $KEY
```

Open `$BASE/docs` (Swagger). Register, log in, Authorize, apply, repeat the same key, watch the status
change, and check the audit trail with the admin key. Take the screenshots listed in
`docs/aws-evidence/README.md`, and record the screen while you do it.
Also capture the console pages: VPC, ECS, target group, RDS, SQS, ECR.

## 6. Load test and dashboard

Start small:

```powershell
locust -f loadtest/locustfile.py --host $BASE --headless -u 20 -r 5 -t 2m --csv loadtest/results/aws-run1 --html loadtest/results/aws-run1.html
```

Then try `-u 50 -r 5 -t 3m`. Open the CloudWatch dashboard (`terraform -chdir=infra/terraform output dashboard_url`)
while it runs and screenshot it. Record users, requests/second, P95/P99 and failures from the Locust report.
Expect registration and login (deliberately CPU-heavy password hashing) to be the first bottleneck: that is a real finding.
Stop at 50 users unless the numbers look healthy.

## 7. Save evidence, then tear down

1. Save screenshots to `docs/aws-evidence/`, the Locust CSV and HTML to `loadtest/results/`.
2. Destroy:

```powershell
cd infra\terraform
terraform destroy
```

3. Verify nothing is left (each should print nothing or empty lists):

```powershell
aws ecs list-clusters
aws rds describe-db-instances --query "DBInstances[].DBInstanceIdentifier"
aws elbv2 describe-load-balancers --query "LoadBalancers[].LoadBalancerName"
aws ecr describe-repositories --query "repositories[].repositoryName"
aws sqs list-queues
aws ec2 describe-nat-gateways --query "NatGateways[?State!='deleted'].NatGatewayId"
aws ec2 describe-addresses --query "Addresses[].PublicIp"
aws ssm describe-parameters --query "Parameters[].Name"
aws logs describe-log-groups --log-group-name-prefix /ecs/ipoflow
```

Screenshot this as `15-cleanup-verified.png`. Check the Billing page again the next day.
When all your AWS work is finished, deactivate or delete the IAM access keys you created.

## Troubleshooting

| Symptom | What to check |
|---|---|
| `terraform validate` errors | Paste the full message; usually a typo or an argument name |
| Tasks keep stopping | `aws logs tail /ecs/ipoflow-dev --since 15m`; common causes: image not pushed, wrong secret, DB not ready yet |
| ALB returns 503 | No healthy targets yet; wait 3-4 minutes, then check the target group |
| `CannotPullContainerError` | Image missing: repeat step 2, then `aws ecs update-service --cluster ipoflow-dev --service api --force-new-deployment` (same for publisher and worker) |
| DB connection errors in the API log | RDS still creating, or the security group; check RDS status is Available |
| Status stays `ACCEPTED` | Publisher or worker not running: look at their log streams |
| Status stays `MANDATE_PENDING` | Callback is failing: check worker log for connection errors to the ALB address |
| Apply fails with an account-plan or "not eligible" message | Tell me the exact message |
| Destroy fails | Re-run `terraform destroy`; if it still fails, send me the error |

## After the session

Add the screenshots and the recording link to the main README under "AWS deployment", state the real
measured numbers, and write "deployed and then torn down to avoid cost". Do not claim availability or
scale you did not measure.
