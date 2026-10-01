# AWS Lambda Image → WebP Converter

An AWS Lambda function that converts images uploaded to an S3 bucket into WebP format.

![Architecture diagram](image%20converter.png)

## How it works

1. A user uploads an image to the `uploads/` folder of an S3 bucket.
2. An S3 event notification triggers the Lambda function.
3. The function downloads the image, converts it to WebP (quality 85) with [Pillow](https://python-pillow.org/), and preserves transparency where present.
4. The result is written to the `converted/` folder, keeping the same relative path:

   ```
   uploads/photo.jpg          → converted/photo.webp
   uploads/products/shoe.png  → converted/products/shoe.webp
   ```

Supported input formats: `.jpg`, `.jpeg`, `.png`, `.gif`, `.bmp`, `.tiff`. Other files, and files outside `uploads/`, are skipped.

## Configuration

| Setting | Where | Default | Description |
|---|---|---|---|
| `DESTINATION_BUCKET` | Lambda environment variable | *(source bucket)* | Bucket to write converted images to. If unset, output goes to the same bucket as the upload. |
| `SOURCE_PREFIX` | Code constant | `uploads/` | Folder watched for new images. |
| `DESTINATION_PREFIX` | Code constant | `converted/` | Folder converted images are written to. |

## Deployment

### 1. Create the function

- **Runtime:** Python 3.12 (or another supported Python 3 runtime)
- **Code:** upload `lambda_function.py` and set the handler to `lambda_function.lambda_handler` (the console default)
- **Memory / timeout:** at least 512 MB and 30 seconds is a sensible start; raise both for large images

### 2. Add Pillow

Pillow isn't included in the Lambda runtime. Either attach a public Pillow Lambda layer for your region and runtime, or build one yourself:

```bash
mkdir -p python && pip install pillow -t python --platform manylinux2014_x86_64 --only-binary=:all:
```

```bash
zip -r pillow-layer.zip python
```

Upload `pillow-layer.zip` as a Lambda layer and attach it to the function. (Use `manylinux2014_aarch64` if your function runs on arm64.)

### 3. IAM permissions

The function's execution role needs:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "s3:GetObject",
      "Resource": "arn:aws:s3:::YOUR-SOURCE-BUCKET/uploads/*"
    },
    {
      "Effect": "Allow",
      "Action": "s3:PutObject",
      "Resource": "arn:aws:s3:::YOUR-DESTINATION-BUCKET/converted/*"
    }
  ]
}
```

plus the standard `AWSLambdaBasicExecutionRole` for CloudWatch logs.

### 4. S3 trigger

On the source bucket, add an event notification:

- **Event type:** `s3:ObjectCreated:*`
- **Prefix:** `uploads/`
- **Suffix:** one notification per extension (e.g. `.png`, `.jpg`, `.jpeg`), since S3 allows only one suffix per rule

> **Avoid recursive invocations.** Always scope the trigger to the `uploads/` prefix. A trigger on the whole bucket would fire again for every file written to `converted/`. The function also skips keys outside `uploads/` as a safeguard.

## Testing

Upload an image and check the output:

```bash
aws s3 cp photo.jpg s3://YOUR-BUCKET/uploads/photo.jpg
```

```bash
aws s3 ls s3://YOUR-BUCKET/converted/
```

Logs are available in CloudWatch under `/aws/lambda/<function-name>`.

## Notes

- Animated GIFs are converted using their first frame only.
- File names with spaces or special characters are supported; S3 URL-encodes event keys and the function decodes them.
