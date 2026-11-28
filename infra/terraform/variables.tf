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
  description = "Email that receives budget alerts."
}

variable "monthly_budget_usd" {
  type        = number
  default     = 5
  description = "Budget alert threshold. Keep it tiny while you are on credits."
}
