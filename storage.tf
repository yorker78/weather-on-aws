resource "aws_s3_bucket" "raw" {
  bucket = "billyyork-weather-raw"
}

resource "aws_s3_bucket_versioning" "raw" {
  bucket = aws_s3_bucket.raw.id
  versioning_configuration {
    status = "Enabled"
  }
}
