import os
import time
import binascii
import requests
from datetime import datetime
from flask import Flask, jsonify
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad

# تأكد من وجود هذه الملفات في نفس المجلد الرئيسي
from secret import key, iv 
import uid_generator_pb2
from zitado_pb2 import Users

app = Flask(__name__)

# كاش في الذاكرة لتخزين التوكن بدلاً من الملفات
token_cache = {
    "token": None,
    "expiry": 0
}

TOKEN_URL = "https://ha-ma-jwt-api.vercel.app/api/token?uid=4687259454&password=hamaUFIIUSIC6-TEAM-D5M"

def format_date(timestamp):
    try:
        return datetime.fromtimestamp(int(timestamp)).strftime('%Y-%m-%d %H:%M:%S')
    except:
        return "Unknown"

def get_valid_token():
    # التحقق من الكاش (صلاحية 3 ساعات)
    if token_cache["token"] and (time.time() < token_cache["expiry"]):
        return token_cache["token"]
        
    try:
        res = requests.get(TOKEN_URL, timeout=10)
        token = res.json().get('token') if 'token' in res.text else res.text.strip()
        token = token.replace('"', '').strip()
        
        # حفظ في الذاكرة
        token_cache["token"] = token
        token_cache["expiry"] = time.time() + 10800
        return token
    except:
        return None

def encrypt_uid(uid):
    try:
        msg = uid_generator_pb2.uid_generator()
        msg.saturn_ = int(uid)
        msg.garena = 1
        data = msg.SerializeToString()
        k = key.encode() if isinstance(key, str) else key
        v = iv.encode() if isinstance(iv, str) else iv
        cipher = AES.new(k[:32], AES.MODE_CBC, v[:16])
        return binascii.hexlify(cipher.encrypt(pad(data, 16))).decode()
    except:
        return None

def fetch_raw_data(enc_hex, token):
    url = "https://clientbp.ggblueshark.com/GetPlayerPersonalShow"
    headers = {
        'User-Agent': 'Dalvik/2.1.0 (Linux; U; Android 9; ASUS_Z01QD Build/PI)',
        'Authorization': f'Bearer {token}',
        'X-GA': 'v1 1',
        'X-Unity-Version': '2018.4.11f1',
        'ReleaseVersion': 'OB53',
        'Content-Type': 'application/x-www-form-urlencoded',
    }
    try:
        res = requests.post(url, headers=headers, data=bytes.fromhex(enc_hex), timeout=15)
        if res.status_code == 200: return res.content.hex()
        return None
    except:
        return None

@app.route('/<uid>', methods=['GET'])
def get_all_player_data(uid):
    token = get_valid_token()
    enc = encrypt_uid(uid)
    if not enc or not token: 
        return jsonify({"error": "Auth failed"}), 500
    
    raw_hex = fetch_raw_data(enc, token)
    if not raw_hex: 
        return jsonify({"error": "No response from game server"}), 404

    try:
        users = Users()
        users.ParseFromString(binascii.unhexlify(raw_hex))
        
        if not users.basicinfo: 
            return jsonify({"error": "Empty data"}), 404
        
        b = users.basicinfo[0]
        result = {
            "status": "success",
            "account_info": {
                "nickname": b.username, "uid": uid, "level": b.level,
                "exp": b.Exp, "region": b.region, "likes": b.likes,
                "created_at": format_date(b.createat),
                "last_login": format_date(b.lastlogin),
                "avatar_id": b.avatar, "banner_id": b.banner
            },
            "rank_stats": {
                "br_points": b.brrankpoint, "cs_points": b.csrankpoint,
                "badges": b.BadgeCount
            },
            "social": {
                "bio": users.bioinfo[0].bio if users.bioinfo else "None",
            },
            "clan": {},
            "clan_admins": []
        }

        if users.claninfo:
            c = users.claninfo[0]
            result["clan"] = {"id": c.clanid, "name": c.clanname, "level": c.guildlevel, "members": c.livemember}

        if users.clanadmin:
            for admin in users.clanadmin:
                result["clan_admins"].append({
                    "admin_id": admin.idadmin, "admin_name": admin.adminname,
                    "level": admin.level, "br_points": admin.brpoint,
                    "cs_points": admin.cspoint, "last_login": format_date(admin.lastlogin)
                })

        return jsonify(result)
    except Exception as e:
        return jsonify({"error": f"Parse Error: {str(e)}"}), 500

@app.route('/')
def info():
    return jsonify({"msg": "Server active", "usage": "/<UID>"})

app = app
