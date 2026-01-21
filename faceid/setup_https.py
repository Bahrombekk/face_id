#!/usr/bin/env python3
"""
SSL sertifikat yaratish va Flask serverini HTTPS bilan ishga tushirish
"""

import os
import socket
from datetime import datetime, timedelta


def get_local_ip():
    """Local IP manzilini olish"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except:
        return "127.0.0.1"


def create_ssl_certificate():
    """Self-signed SSL certificate yaratish"""
    try:
        from cryptography import x509
        from cryptography.x509.oid import NameOID
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import rsa
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.backends import default_backend

        print("🔐 SSL sertifikat yaratilmoqda...")

        # Private key yaratish
        private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048,
            backend=default_backend()
        )

        # Local IP olish
        local_ip = get_local_ip()

        # Certificate subject va issuer
        subject = issuer = x509.Name([
            x509.NameAttribute(NameOID.COUNTRY_NAME, u"UZ"),
            x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, u"Tashkent"),
            x509.NameAttribute(NameOID.LOCALITY_NAME, u"Tashkent"),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, u"FaceID Local"),
            x509.NameAttribute(NameOID.COMMON_NAME, local_ip),
        ])

        # IP manzilni to'g'ri formatga o'tkazish
        import ipaddress
        try:
            ip_obj = ipaddress.ip_address(local_ip)
        except:
            ip_obj = ipaddress.ip_address("127.0.0.1")

        # Certificate yaratish
        cert = x509.CertificateBuilder().subject_name(
            subject
        ).issuer_name(
            issuer
        ).public_key(
            private_key.public_key()
        ).serial_number(
            x509.random_serial_number()
        ).not_valid_before(
            datetime.utcnow()
        ).not_valid_after(
            datetime.utcnow() + timedelta(days=365)
        ).add_extension(
            x509.SubjectAlternativeName([
                x509.DNSName(u"localhost"),
                x509.DNSName(u"*.local"),
                x509.IPAddress(ip_obj),
            ]),
            critical=False,
        ).sign(private_key, hashes.SHA256(), default_backend())

        # Certificate faylga yozish
        with open("cert.pem", "wb") as f:
            f.write(cert.public_bytes(serialization.Encoding.PEM))

        # Private key faylga yozish
        with open("key.pem", "wb") as f:
            f.write(private_key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.TraditionalOpenSSL,
                encryption_algorithm=serialization.NoEncryption()
            ))

        print("✅ SSL sertifikat muvaffaqiyatli yaratildi!")
        print(f"   cert.pem va key.pem fayllari yaratildi")
        print(f"   IP: {local_ip}")
        return True

    except ImportError:
        print("❌ 'cryptography' kutubxonasi topilmadi!")
        print("   O'rnatish: pip install cryptography")
        return False
    except Exception as e:
        print(f"❌ Xatolik: {e}")
        return False


if __name__ == "__main__":
    print("=" * 60)
    print("🔐 HTTPS Setup - SSL Certificate Generator")
    print("=" * 60)

    if create_ssl_certificate():
        local_ip = get_local_ip()
        print("\n" + "=" * 60)
        print("📱 Telefonda ochish uchun:")
        print(f"   https://{local_ip}:5000")
        print("=" * 60)
        print("\n⚠️  MUHIM!")
        print("1. Birinchi marta ochganingizda brauzer 'Not Secure' deydi")
        print("2. 'Advanced' yoki 'Batafsil' bosing")
        print("3. 'Proceed to {0}' yoki 'Davom etish' bosing".format(local_ip))
        print("4. Keyin kamera ishlaydi!")
        print("=" * 60)
    else:
        print("\n❌ SSL sertifikat yaratilmadi!")
        print("Iltimos 'cryptography' kutubxonasini o'rnating:")
        print("pip install cryptography")