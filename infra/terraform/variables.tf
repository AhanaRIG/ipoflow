variable "aws_region" {
  type    = string
  default = "ap-south-1"
}

variable "project" {
  type    = string
  default = "ipoflow"
}

variable "environment" {
  type    = string
  default = "dev"
}

variable "alert_email" {
  type        = string
  description = "Email that receives budget and CloudWatch alarm notifications."
}

variable "monthly_budget_usd" {
  type        = number
  default     = 5
  description = "Budget alert threshold. Keep it tiny while you are on credits."
}

variable "image_tag" {
  type        = string
  default     = "latest"
  description = "Tag of the app image in ECR."
}

variable "db_instance_class" {
  type    = string
  default = "db.t4g.micro"
}

variable "api_min_tasks" {
  type    = number
  default = 1
}

variable "api_max_tasks" {
  type        = number
  default     = 3
  description = "Upper bound for API auto scaling. Keep it low to cap cost."
}
