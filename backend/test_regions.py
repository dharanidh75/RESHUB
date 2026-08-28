import socket
import psycopg2
import sys

regions = [
    "us-east-1", "us-east-2", "us-west-1", "us-west-2",
    "eu-central-1", "eu-west-1", "eu-west-2", "eu-west-3", "eu-north-1",
    "ap-south-1", "ap-northeast-1", "ap-northeast-2", "ap-northeast-3",
    "ap-southeast-1", "ap-southeast-2", "ca-central-1", "sa-east-1"
]

project_ref = "gkqdwvlrmbgonwzptfpy"
password = "DharaniDh_75"

for region in regions:
    host = f"aws-0-{region}.pooler.supabase.com"
    print(f"Trying {host}...", flush=True)
    try:
        # Check if hostname resolves to IPv4 first to avoid hanging on non-existent
        socket.gethostbyname(host)
        
        # Connect using psycopg2
        conn_str = f"postgresql://postgres.{project_ref}:{password}@{host}:6543/postgres"
        conn = psycopg2.connect(conn_str, connect_timeout=3)
        print(f"\nSUCCESS: {conn_str}", flush=True)
        conn.close()
        sys.exit(0)
    except socket.gaierror:
        pass
    except Exception as e:
        pass
print("\nFailed to find region.", flush=True)
