import pytest
import sys, os

# Ensure project root is on path
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

import firebase_admin
from firebase_admin import credentials, firestore

# --- Firebase initialization (guarded so it only runs once) ---
if not firebase_admin._apps:
    cred = credentials.Certificate("serviceAccountKey.json")
    firebase_admin.initialize_app(cred)

db = firestore.client()

# TEST 1 — Add Attendance Document
def test_firestore_add_attendance_integration():
    doc_ref = db.collection("attendance").document()

    test_data = {
        "user_email": "integration@test.com",
        "event_code": "INT123",
        "call_name": "Integration Call",
        "call_length": "45",
        "created_by": "tester@example.com"
    }

    doc_ref.set(test_data)

    snapshot = doc_ref.get()
    assert snapshot.exists

    data = snapshot.to_dict()
    assert data["user_email"] == "integration@test.com"
    assert data["event_code"] == "INT123"
    assert data["call_length"] == "45"

    doc_ref.delete()

# TEST 2 — Add Community Code Document
def test_firestore_add_community_code_integration():
    doc_ref = db.collection("community_codes").document()

    test_data = {
        "community_codes": "XYZ999",
        "community_name": "Integration Test Group",
        "user_email": "integration@test.com"
    }

    doc_ref.set(test_data)

    snapshot = doc_ref.get()
    assert snapshot.exists

    data = snapshot.to_dict()
    assert data["community_codes"] == "XYZ999"
    assert data["community_name"] == "Integration Test Group"

    doc_ref.delete()

# TEST 3 — Add User Document
def test_firestore_add_user_integration():
    doc_ref = db.collection("users").document()

    test_data = {
        "email": "integration_user@test.com",
        "full_name": "Integration User",
        "role": "tester"
    }

    doc_ref.set(test_data)

    snapshot = doc_ref.get()
    assert snapshot.exists

    data = snapshot.to_dict()
    assert data["email"] == "integration_user@test.com"
    assert data["role"] == "tester"

    doc_ref.delete()

# TEST 4 — OTP Storage Integration
def test_firestore_store_otp_integration():
    doc_ref = db.collection("otp_codes").document()

    test_data = {
        "email": "otp@test.com",
        "otp": "123456",
        "timestamp": "2026-06-06T12:00:00Z"
    }

    doc_ref.set(test_data)

    snapshot = doc_ref.get()
    assert snapshot.exists

    data = snapshot.to_dict()
    assert data["otp"] == "123456"

    doc_ref.delete()

# TEST 5 — Settings Storage Integration
def test_firestore_settings_integration():
    doc_ref = db.collection("settings").document()

    test_data = {
        "theme": "dark",
        "notifications": True,
        "user_email": "integration@test.com"
    }

    doc_ref.set(test_data)

    snapshot = doc_ref.get()
    assert snapshot.exists

    data = snapshot.to_dict()
    assert data["theme"] == "dark"
    assert data["notifications"] is True

    doc_ref.delete()
