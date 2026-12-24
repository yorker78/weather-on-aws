resource "aws_sns_topic" "weather_healthcheck" {
  name = "weather_healthcheck"
}

resource "aws_cloudwatch_metric_alarm" "weather_healthcheck" {
  alarm_name          = "Weather_Loads_Stopped"
  namespace           = "Weather"
  metric_name         = "LoadSucceeded"
  statistic           = "Sum"
  period              = 3600
  evaluation_periods  = 3
  comparison_operator = "LessThanThreshold"
  threshold           = 1
  treat_missing_data  = "breaching"
  alarm_actions       = [aws_sns_topic.weather_healthcheck.arn]
  ok_actions          = [aws_sns_topic.weather_healthcheck.arn]
}