import boto3
import io
import os
from urllib.parse import unquote_plus
from PIL import Image

s3_client = boto3.client('s3')

# Optional: set the DESTINATION_BUCKET environment variable to write output to a
# different bucket. If unset, converted images are written to the source bucket.
DESTINATION_BUCKET = os.environ.get('DESTINATION_BUCKET')

# Folder configuration
SOURCE_PREFIX = "uploads/"
DESTINATION_PREFIX = "converted/"

# Supported image formats
SUPPORTED_EXTENSIONS = ('.jpg', '.jpeg', '.png', '.gif', '.bmp', '.tiff')

def lambda_handler(event, context):
    for record in event['Records']:
        source_bucket = record['s3']['bucket']['name']
        # S3 event keys are URL-encoded (e.g. spaces arrive as "+")
        object_key = unquote_plus(record['s3']['object']['key'])

        # ✅ Only process files inside the "uploads/" folder
        if not object_key.startswith(SOURCE_PREFIX):
            print(f"Skipping file outside uploads folder: {object_key}")
            continue

        # ✅ Only process supported image formats
        if not object_key.lower().endswith(SUPPORTED_EXTENSIONS):
            print(f"Skipping unsupported file type: {object_key}")
            continue

        print(f"Processing: s3://{source_bucket}/{object_key}")

        # Download the image from S3
        response = s3_client.get_object(Bucket=source_bucket, Key=object_key)
        image_data = response['Body'].read()

        # Convert to WebP using Pillow
        image = Image.open(io.BytesIO(image_data))

        # Preserve transparency for PNG images
        if image.mode in ("RGBA", "LA", "P"):
            image = image.convert("RGBA")
        else:
            image = image.convert("RGB")

        webp_buffer = io.BytesIO()
        image.save(webp_buffer, format="WEBP", quality=85)
        webp_buffer.seek(0)

        # Strip "uploads/" prefix and build the "converted/" destination key
        # e.g. uploads/photo.jpg → converted/photo.webp
        relative_path = object_key[len(SOURCE_PREFIX):]
        base_key = os.path.splitext(relative_path)[0]
        webp_key = f"{DESTINATION_PREFIX}{base_key}.webp"

        # Upload converted image
        destination = DESTINATION_BUCKET or source_bucket
        s3_client.put_object(
            Bucket=destination,
            Key=webp_key,
            Body=webp_buffer,
            ContentType='image/webp'
        )

        print(f"✅ Saved: s3://{destination}/{webp_key}")

    return {"statusCode": 200, "body": "Conversion complete"}
