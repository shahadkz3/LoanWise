"""Separate SDK process: its dependency tree never enters inference sys.modules."""
import os
from pathlib import Path
import re
import sys
# This directory is a separate pinned pip --target installation in the image.
sys.path.insert(0, '/opt/aws-sdk')


def download(s3, bucket, release_id, version_id, output):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,63}', release_id) or not version_id or version_id == 'null':
        raise ValueError('Versioned release configuration is required')
    response = s3.get_object(Bucket=bucket, Key=f'releases/{release_id}/bundle.tar.gz', VersionId=version_id)
    try:
        if response.get('VersionId') != version_id or response.get('ContentLength', 0) > 64*1024*1024:
            raise ValueError('Invalid S3 release object')
        total = 0
        with Path(output).open('xb') as stream:
            while data := response['Body'].read(1024*1024):
                total += len(data)
                if total > 64*1024*1024:
                    raise ValueError('Release exceeds download limit')
                stream.write(data)
    finally:
        response['Body'].close()

if __name__ == '__main__':
    import boto3
    from botocore.config import Config
    try:
        download(boto3.client('s3',config=Config(connect_timeout=3,read_timeout=10,retries={'max_attempts':2,'mode':'standard'})),
                 os.environ['LOANWISE_ARTIFACT_BUCKET'], os.environ['LOANWISE_RELEASE_ID'],
                 os.environ['LOANWISE_BUNDLE_VERSION_ID'], sys.argv[1])
    except Exception:
        # SDK details might include request identifiers/credential context; never print them.
        sys.exit('RELEASE_DOWNLOAD_FAILED')
