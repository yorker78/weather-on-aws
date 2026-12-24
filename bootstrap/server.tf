data "aws_iam_policy_document" "server" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["ec2.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "server" {
  name               = "weather-server"
  assume_role_policy = data.aws_iam_policy_document.server.json
}

resource "aws_iam_role_policy_attachment" "server" {
  role       = aws_iam_role.server.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_iam_instance_profile" "server" {
  name = "weather-server"
  role = aws_iam_role.server.name
}

resource "aws_iam_role_policy" "github_apply_pass_server" {
  name = "pass-server-role"
  role = aws_iam_role.github_apply.name

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = "iam:PassRole"
      Resource = aws_iam_role.server.arn
    }]
  })
}

resource "aws_iam_role_policy" "server_put_s3" {
  name = "put-raw-weather"
  role = aws_iam_role.server.name

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = "s3:PutObject"
      Resource = "arn:aws:s3:::billyyork-weather-raw/*"
    }]
  })
}

resource "aws_iam_role_policy" "server_put_metrics" {
  name = "put-weather-metrics"
  role = aws_iam_role.server.name

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = "cloudwatch:PutMetricData"
      Resource = "*"
      Condition = {
        StringEquals = {
          "cloudwatch:namespace" = "Weather"
        }
      }
    }]
  })
}