"""Run in its own isolated Python process, never import into inference."""
import sys
sys.path.insert(0,'/opt/aws-sdk')
import importlib.metadata
import boto3
import botocore
import dateutil
assert boto3.__version__=='1.44.12' and botocore.__version__=='1.44.12'
assert dateutil.__version__=='2.9.0.post0'
print('Isolated SDK imports and pins passed; no AWS call performed.')
