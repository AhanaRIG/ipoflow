resource "aws_ecr_repository" "app" {
  name         = "${var.project}-${var.environment}"
  force_delete = true # lets `terraform destroy` remove it even if it still has images

  image_scanning_configuration {
    scan_on_push = true
  }
}
