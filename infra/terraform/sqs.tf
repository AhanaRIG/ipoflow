resource "aws_sqs_queue" "dlq" {
  name                      = "${var.project}-${var.environment}-events-dlq"
  message_retention_seconds = 1209600 # 14 days to investigate failures
}

resource "aws_sqs_queue" "events" {
  name                       = "${var.project}-${var.environment}-events"
  visibility_timeout_seconds = 30 # must be longer than the worker's processing time
  receive_wait_time_seconds  = 10 # long polling: fewer empty receives, lower cost

  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.dlq.arn
    maxReceiveCount     = 5
  })
}
