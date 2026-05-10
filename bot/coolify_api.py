import base64
import json
import os
import uuid
import hmac
import hashlib
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad
import psycopg2
from datetime import datetime
from dotenv import load_dotenv
import logging

load_dotenv()
logger = logging.getLogger(__name__)

class LaravelCrypt:
    def __init__(self, key_base64):
        if not key_base64:
            raise ValueError("DEBUG_ERR: COOLIFY_APP_KEY_MISSING")
        if key_base64.startswith('base64:'):
            key_base64 = key_base64[7:]
        self.key = base64.b64decode(key_base64)

    def encrypt(self, value):
        serialized_value = f's:{len(value)}:"{value}";'.encode('utf-8')
        iv = os.urandom(16)
        cipher = AES.new(self.key, AES.MODE_CBC, iv)
        encrypted_value = cipher.encrypt(pad(serialized_value, AES.block_size))
        iv_base64 = base64.b64encode(iv).decode('utf-8')
        value_base64 = base64.b64encode(encrypted_value).decode('utf-8')
        mac_payload = iv_base64 + value_base64
        mac = hmac.new(self.key, mac_payload.encode('utf-8'), hashlib.sha256).hexdigest()
        json_data = {"iv": iv_base64, "value": value_base64, "mac": mac, "tag": ""}
        return base64.b64encode(json.dumps(json_data).encode('utf-8')).decode('utf-8')

class CoolifyAPI:
    def __init__(self):
        self.db_host = os.getenv("COOLIFY_DB_HOST", "92.113.21.216")
        self.db_port = os.getenv("COOLIFY_DB_PORT", "5432")
        self.db_name = os.getenv("COOLIFY_DB_NAME", "coolify")
        self.db_user = os.getenv("COOLIFY_DB_USER", "coolify")
        self.db_pass = os.getenv("COOLIFY_DB_PASSWORD", "G7R2phbZs8ouZLql09NTcwlBt38wEXMp1yxixFLFIAg=")
        self.app_key = os.getenv("COOLIFY_APP_KEY")
        self.team_id = os.getenv("COOLIFY_TEAM_ID", "3")

    async def invite_member(self, email):
        logger.info(f"DB_DEBUG: Starting invite process for {email}")
        try:
            conn = psycopg2.connect(
                host=self.db_host,
                port=self.db_port,
                database=self.db_name,
                user=self.db_user,
                password=self.db_pass,
                connect_timeout=10
            )
            cur = conn.cursor()
            
            invitation_uuid = str(uuid.uuid4())
            crypt = LaravelCrypt(self.app_key)
            token = crypt.encrypt(invitation_uuid)
            full_link = f"https://coolify.magicaikrd.com/auth/link?token={token}"
            
            now = datetime.now()
            query = """
            INSERT INTO team_invitations (uuid, team_id, email, role, link, via, created_at, updated_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (team_id, email) DO UPDATE SET link = EXCLUDED.link, updated_at = EXCLUDED.updated_at
            RETURNING link;
            """
            cur.execute(query, (invitation_uuid, int(self.team_id), email, 'member', full_link, 'link', now, now))
            result = cur.fetchone()
            conn.commit()
            cur.close()
            conn.close()
            
            if not result:
                return {"success": False, "error": "INVITATION_NOT_CREATED: Query returned no result."}
                
            return {"success": True, "data": {"link": result[0]}}
        except psycopg2.Error as e:
            logger.error(f"DB_DEBUG_DATABASE_ERROR: {e.pgcode} - {e.pgerror}")
            return {"success": False, "error": f"COOLIFY_DB_ERROR ({e.pgcode}): {e.pgerror}"}
        except Exception as e:
            logger.error(f"DB_DEBUG_GENERIC_ERROR: {e}")
            return {"success": False, "error": f"INTERNAL_ERROR: {str(e)}"}
