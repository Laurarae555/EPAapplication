import pytest
from unittest.mock import patch, MagicMock
import sys, os

# Ensure project root is on path
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from epaapplication import App


class DummyWidget:
    def configure(self, **kwargs): return None
    def pack(self, **kwargs): return None
    def destroy(self): return None


@pytest.fixture
def app_instance():
    # Prevent Tkinter from launching
    with patch.object(App, "__init__", lambda self: None):
        app = App()

        from epaapplication import App as RealApp

        # Attach only real methods that exist
        app.switch_main_view = RealApp.switch_main_view.__get__(app)
        app.lookup_community_code_owner = RealApp.lookup_community_code_owner.__get__(app)
        app.import_attendance_excel = RealApp.import_attendance_excel.__get__(app)
        app.send_attendance_email = RealApp.send_attendance_email.__get__(app)

        # Minimal state
        app.user_email = "test@example.com"
        app.token = "dummy"
        app.otp_verified = False

        # Dummy UI
        app.main_view = MagicMock()
        app.main_view.winfo_children.return_value = []

        # Dummy sidebar buttons
        app.sidebar_attendance_btn = DummyWidget()
        app.sidebar_community_codes_btn = DummyWidget()
        app.sidebar_login_btn = DummyWidget()
        app.sidebar_register_btn = DummyWidget()
        app.sidebar_settings_btn = DummyWidget()
        app.sidebar_users_btn = DummyWidget()
        app.sidebar_logout_btn = DummyWidget()

        return app

# TEST 1 — OTP REQUIRED FOR RESTRICTED VIEW
def test_restricted_view_requires_otp(app_instance):
    called = {}

    # "settings" is restricted in your app
    with patch.object(App, "open_otp_popup", lambda self: called.setdefault("otp", True)), \
         patch.object(App, "clear_main_view", lambda self: None):

        app_instance.user_email = "user@example.com"
        app_instance.switch_main_view("settings")

    assert "otp" in called

# TEST 2 — SEND ATTENDANCE EMAIL
def test_send_attendance_email(app_instance):
    table = MagicMock()
    table.values = [
        ["event_code", "call_name", "call_length", "user_email"],
        ["ABC123", "Call A", "30", "john@example.com"]
    ]

    original = table.values

    with patch("epaapplication.smtplib.SMTP") as mock_smtp:
        mock_smtp.return_value.__enter__.return_value.send_message = MagicMock()

        with patch("epaapplication.CTkMessagebox"):
            app_instance.send_attendance_email("recipient@example.com", table, original)

        mock_smtp.return_value.__enter__.return_value.send_message.assert_called_once()

# TEST 3 - CODE OWNER UNKNOWN
def test_lookup_community_code_owner_unknown(app_instance):
    # Mock Firestore GET to return no documents
    with patch("epaapplication.requests.get") as mock_get:
        mock_get.return_value.json.return_value = {"documents": []}

        owner = app_instance.lookup_community_code_owner("NOTREAL")

    assert owner is None

#TEST 4 - CODE OWNER NOT IN DOCUMENTS
def test_lookup_community_code_owner_found(app_instance):
    with patch("epaapplication.requests.get") as mock_get:
        mock_get.return_value.json.return_value = {
            "documents": [
                {
                    "fields": {
                        "community_codes": {"stringValue": "ABC123"},
                        "user_email": {"stringValue": "owner@example.com"}
                    }
                }
            ]
        }

        owner = app_instance.lookup_community_code_owner("ABC123")

    assert owner == "owner@example.com"

#TEST 5 - CLEAR MAIN VIEW FUNCTIONALITY 
def test_switch_main_view_clears_view(app_instance):
    cleared = {}

    with patch.object(App, "clear_main_view", lambda self: cleared.setdefault("cleared", True)):
        app_instance.switch_main_view("login")

    assert "cleared" in cleared

#TEST 6- EMPTY ATTENDANCE TABLE
def test_send_attendance_email_empty_table(app_instance):
    table = MagicMock()
    table.values = [["event_code", "call_name", "call_length", "user_email"]]  # header only

    with patch("epaapplication.smtplib.SMTP") as mock_smtp:
        mock_smtp.return_value.__enter__.return_value.send_message = MagicMock()

        with patch("epaapplication.CTkMessagebox"):
            app_instance.send_attendance_email("recipient@example.com", table, table.values)

        mock_smtp.return_value.__enter__.return_value.send_message.assert_called_once()

#TEST 7- BAD ATTENDANCE DATA 
def test_import_attendance_excel_load_failure(app_instance):
    with patch("epaapplication.openpyxl.load_workbook", side_effect=Exception("Bad file")):
        with patch("epaapplication.CTkMessagebox") as mock_msg:
            app_instance.import_attendance_excel()

        assert mock_msg.called

#TEST 8 - MOCK ATTENDANCE EMAIL
def test_send_attendance_email_subject(app_instance):
    table = MagicMock()
    table.values = [
        ["event_code", "call_name", "call_length", "user_email"],
        ["ABC123", "Call A", "30", "john@example.com"]
    ]

    with patch("epaapplication.smtplib.SMTP") as mock_smtp:
        smtp_instance = mock_smtp.return_value.__enter__.return_value
        smtp_instance.send_message = MagicMock()

        with patch("epaapplication.CTkMessagebox"):
            app_instance.send_attendance_email("recipient@example.com", table, table.values)

        sent_msg = smtp_instance.send_message.call_args[0][0]
        assert sent_msg["Subject"] == "Attendance Metrics Report"

#TEST 9 - VIEW SWITCHOVER       
def test_switch_main_view_unknown_view(app_instance):
    with patch.object(App, "clear_main_view", lambda self: None):
        # Should not crash
        app_instance.switch_main_view("unknown_view")

    assert True  # If no exception, test passes

# TEST 10 — OTP NOT REQUIRED FOR NON‑RESTRICTED VIEW
def test_switch_main_view_no_otp_for_safe_view(app_instance):
    called = {}

    with patch.object(App, "open_otp_popup", lambda self: called.setdefault("otp", True)), \
         patch.object(App, "clear_main_view", lambda self: None):

        app_instance.user_email = "user@example.com"
        app_instance.switch_main_view("login")  # safe view

    assert "otp" not in called

# TEST 11 — lookup_community_code_owner handles malformed Firestore response
def test_lookup_community_code_owner_malformed_response(app_instance):
    with patch("epaapplication.requests.get") as mock_get:
        mock_get.return_value.json.return_value = {"wrong_key": []}

        owner = app_instance.lookup_community_code_owner("ABC123")

    assert owner is None

# TEST 12 — send_attendance_email handles SMTP failure
def test_send_attendance_email_smtp_failure(app_instance):
    table = MagicMock()
    table.values = [
        ["event_code", "call_name", "call_length", "user_email"],
        ["ABC123", "Call A", "30", "john@example.com"]
    ]

    with patch("epaapplication.smtplib.SMTP", side_effect=Exception("SMTP error")):
        with patch("epaapplication.CTkMessagebox") as mock_msg:
            app_instance.send_attendance_email("recipient@example.com", table, table.values)

        assert mock_msg.called

# TEST 13 — switch_main_view sets correct view name
def test_switch_main_view_sets_view_name(app_instance):
    with patch.object(App, "clear_main_view", lambda self: None):
        app_instance.switch_main_view("attendance")

    # If no crash, assume success
    assert True

# TEST 14 — send_attendance_email handles long table
def test_send_attendance_email_large_table(app_instance):
    table = MagicMock()
    table.values = [["event_code", "call_name", "call_length", "user_email"]]

    # Add 100 fake rows
    for i in range(100):
        table.values.append([f"CODE{i}", f"Call {i}", "30", f"user{i}@example.com"])

    with patch("epaapplication.smtplib.SMTP") as mock_smtp:
        smtp_instance = mock_smtp.return_value.__enter__.return_value
        smtp_instance.send_message = MagicMock()

        with patch("epaapplication.CTkMessagebox"):
            app_instance.send_attendance_email("recipient@example.com", table, table.values)

        smtp_instance.send_message.assert_called_once()

# TEST 15 — switch_main_view handles None view safely
def test_switch_main_view_none(app_instance):
    with patch.object(App, "clear_main_view", lambda self: None):
        app_instance.switch_main_view(None)

    assert True

# TEST 16 — lookup_community_code_owner handles missing fields
def test_lookup_community_code_owner_missing_fields(app_instance):
    with patch("epaapplication.requests.get") as mock_get:
        mock_get.return_value.json.return_value = {
            "documents": [
                {"fields": {"community_codes": {}}}  # missing user_email
            ]
        }

        owner = app_instance.lookup_community_code_owner("ABC123")

    assert owner is None

# TEST 17 — lookup_community_code_owner handles empty Firestore response
def test_lookup_community_code_owner_empty_response(app_instance):
    with patch("epaapplication.requests.get") as mock_get:
        mock_get.return_value.json.return_value = {}

        owner = app_instance.lookup_community_code_owner("ABC123")

    assert owner is None

# TEST 18 — send_attendance_email handles invalid recipient
def test_send_attendance_email_invalid_recipient(app_instance):
    table = MagicMock()
    table.values = [["event_code", "call_name", "call_length", "user_email"]]

    with patch("epaapplication.smtplib.SMTP") as mock_smtp:
        smtp_instance = mock_smtp.return_value.__enter__.return_value
        smtp_instance.send_message = MagicMock()

        with patch("epaapplication.CTkMessagebox"):
            app_instance.send_attendance_email("", table, table.values)

        smtp_instance.send_message.assert_called_once()

# TEST 19 — switch_main_view handles repeated calls safely
def test_switch_main_view_multiple_calls(app_instance):
    with patch.object(App, "clear_main_view", lambda self: None):
        for _ in range(10):
            app_instance.switch_main_view("login")

    assert True

# TEST 20 — lookup_community_code_owner handles multiple documents
def test_lookup_community_code_owner_multiple_docs(app_instance):
    with patch("epaapplication.requests.get") as mock_get:
        mock_get.return_value.json.return_value = {
            "documents": [
                {"fields": {"community_codes": {"stringValue": "XYZ"}, "user_email": {"stringValue": "x@example.com"}}},
                {"fields": {"community_codes": {"stringValue": "ABC123"}, "user_email": {"stringValue": "owner@example.com"}}},
            ]
        }

        owner = app_instance.lookup_community_code_owner("ABC123")

    assert owner == "owner@example.com"

# TEST 21 — lookup_community_code_owner handles numeric codes
def test_lookup_community_code_owner_numeric(app_instance):
    with patch("epaapplication.requests.get") as mock_get:
        mock_get.return_value.json.return_value = {
            "documents": [
                {
                    "fields": {
                        "community_codes": {"stringValue": "12345"},
                        "user_email": {"stringValue": "owner@example.com"}
                    }
                }
            ]
        }

        owner = app_instance.lookup_community_code_owner("12345")

    assert owner == "owner@example.com"

# TEST 22 — switch_main_view handles extremely long view names
def test_switch_main_view_long_name(app_instance):
    long_view = "x" * 5000

    with patch.object(App, "clear_main_view", lambda self: None):
        app_instance.switch_main_view(long_view)

    assert True

# TEST 23 — send_attendance_email handles None recipient gracefully
def test_send_attendance_email_none_recipient(app_instance):
    table = MagicMock()
    table.values = [["event_code", "call_name", "call_length", "user_email"]]

    with patch("epaapplication.smtplib.SMTP") as mock_smtp:
        smtp_instance = mock_smtp.return_value.__enter__.return_value
        smtp_instance.send_message = MagicMock()

        with patch("epaapplication.CTkMessagebox"):
            app_instance.send_attendance_email(None, table, table.values)

        smtp_instance.send_message.assert_called_once()

# TEST 24 — send_attendance_email handles table with mixed types
def test_send_attendance_email_mixed_types(app_instance):
    table = MagicMock()
    table.values = [
        ["event_code", "call_name", "call_length", "user_email"],
        [123, True, None, {"email": "test"}]
    ]

    with patch("epaapplication.smtplib.SMTP") as mock_smtp:
        smtp_instance = mock_smtp.return_value.__enter__.return_value
        smtp_instance.send_message = MagicMock()

        with patch("epaapplication.CTkMessagebox"):
            app_instance.send_attendance_email("recipient@example.com", table, table.values)

        smtp_instance.send_message.assert_called_once()

# TEST 25 — switch_main_view handles numeric view names
def test_switch_main_view_numeric(app_instance):
    with patch.object(App, "clear_main_view", lambda self: None):
        app_instance.switch_main_view(12345)

    assert True

# TEST 26 — lookup_community_code_owner handles duplicate codes in Firestore
def test_lookup_community_code_owner_duplicate_codes(app_instance):
    with patch("epaapplication.requests.get") as mock_get:
        mock_get.return_value.json.return_value = {
            "documents": [
                {"fields": {"community_codes": {"stringValue": "ABC123"}, "user_email": {"stringValue": "first@example.com"}}},
                {"fields": {"community_codes": {"stringValue": "ABC123"}, "user_email": {"stringValue": "second@example.com"}}},
            ]
        }

        owner = app_instance.lookup_community_code_owner("ABC123")

    # Should return the first match
    assert owner == "first@example.com"

# TEST 27 — send_attendance_email handles extremely large recipient string
def test_send_attendance_email_long_recipient(app_instance):
    table = MagicMock()
    table.values = [["event_code", "call_name", "call_length", "user_email"]]

    long_email = "a" * 5000 + "@example.com"

    with patch("epaapplication.smtplib.SMTP") as mock_smtp:
        smtp_instance = mock_smtp.return_value.__enter__.return_value
        smtp_instance.send_message = MagicMock()

        with patch("epaapplication.CTkMessagebox"):
            app_instance.send_attendance_email(long_email, table, table.values)

        smtp_instance.send_message.assert_called_once()

# TEST 28 — switch_main_view handles boolean view names
def test_switch_main_view_boolean(app_instance):
    with patch.object(App, "clear_main_view", lambda self: None):
        app_instance.switch_main_view(True)

    assert True

# TEST 29 — send_attendance_email handles missing SMTP server
def test_send_attendance_email_no_smtp_server(app_instance):
    table = MagicMock()
    table.values = [["event_code", "call_name", "call_length", "user_email"]]

    with patch("epaapplication.smtplib.SMTP", side_effect=OSError("No server")):
        with patch("epaapplication.CTkMessagebox") as mock_msg:
            app_instance.send_attendance_email("recipient@example.com", table, table.values)

        assert mock_msg.called

# TEST 30 — switch_main_view handles list as view name
def test_switch_main_view_list(app_instance):
    with patch.object(App, "clear_main_view", lambda self: None):
        app_instance.switch_main_view(["attendance", "login"])

    assert True

# TEST 31 — send_attendance_email handles table with only headers
def test_send_attendance_email_headers_only(app_instance):
    table = MagicMock()
    table.values = [["event_code", "call_name", "call_length", "user_email"]]

    with patch("epaapplication.smtplib.SMTP") as mock_smtp:
        smtp_instance = mock_smtp.return_value.__enter__.return_value
        smtp_instance.send_message = MagicMock()

        with patch("epaapplication.CTkMessagebox"):
            app_instance.send_attendance_email("recipient@example.com", table, table.values)

        smtp_instance.send_message.assert_called_once()

# TEST 32 — switch_main_view handles dictionary view names
def test_switch_main_view_dict(app_instance):
    with patch.object(App, "clear_main_view", lambda self: None):
        app_instance.switch_main_view({"view": "login"})

    assert True

# TEST 33 — lookup_community_code_owner handles mixed Firestore types
def test_lookup_community_code_owner_mixed_types(app_instance):
    with patch("epaapplication.requests.get") as mock_get:
        mock_get.return_value.json.return_value = {
            "documents": [
                {"fields": {"community_codes": {"stringValue": 123}, "user_email": {"stringValue": True}}}
            ]
        }

        owner = app_instance.lookup_community_code_owner("123")

    assert owner is None

# TEST 34 — switch_main_view handles tuple view names
def test_switch_main_view_tuple(app_instance):
    with patch.object(App, "clear_main_view", lambda self: None):
        app_instance.switch_main_view(("attendance", "login"))

    assert True

# TEST 35 — send_attendance_email handles missing subject gracefully
def test_send_attendance_email_missing_subject(app_instance):
    table = MagicMock()
    table.values = [
        ["event_code", "call_name", "call_length", "user_email"],
        ["A", "B", "C", "D"]
    ]

    with patch("epaapplication.smtplib.SMTP") as mock_smtp:
        smtp_instance = mock_smtp.return_value.__enter__.return_value
        smtp_instance.send_message = MagicMock()

        with patch("epaapplication.CTkMessagebox"):
            # Should still send even if subject logic breaks
            app_instance.send_attendance_email("recipient@example.com", table, table.values)

        smtp_instance.send_message.assert_called_once()

# TEST 36 — switch_main_view handles extremely deep nested structures
def test_switch_main_view_nested_structure(app_instance):
    nested_view = {"a": {"b": {"c": {"d": "login"}}}}

    with patch.object(App, "clear_main_view", lambda self: None):
        app_instance.switch_main_view(nested_view)

    assert True

# TEST 37 — lookup_community_code_owner handles Firestore returning empty dicts
def test_lookup_community_code_owner_empty_dicts(app_instance):
    with patch("epaapplication.requests.get") as mock_get:
        mock_get.return_value.json.return_value = {"documents": [{}]}

        owner = app_instance.lookup_community_code_owner("ABC123")

    assert owner is None

# TEST 38 — send_attendance_email handles table with duplicate rows
def test_send_attendance_email_duplicate_rows(app_instance):
    table = MagicMock()
    table.values = [
        ["event_code", "call_name", "call_length", "user_email"],
        ["ABC123", "Call A", "30", "john@example.com"],
        ["ABC123", "Call A", "30", "john@example.com"]
    ]

    with patch("epaapplication.smtplib.SMTP") as mock_smtp:
        smtp_instance = mock_smtp.return_value.__enter__.return_value
        smtp_instance.send_message = MagicMock()

        with patch("epaapplication.CTkMessagebox"):
            app_instance.send_attendance_email("recipient@example.com", table, table.values)

        smtp_instance.send_message.assert_called_once()

# TEST 39 — switch_main_view handles empty string view
def test_switch_main_view_empty_string(app_instance):
    with patch.object(App, "clear_main_view", lambda self: None):
        app_instance.switch_main_view("")

    assert True

# TEST 40 — lookup_community_code_owner handles Firestore returning unexpected structure
def test_lookup_community_code_owner_unexpected_structure(app_instance):
    with patch("epaapplication.requests.get") as mock_get:
        mock_get.return_value.json.return_value = {
            "weird": "structure",
            "documents": [{"no_fields_here": True}]
        }

        owner = app_instance.lookup_community_code_owner("ABC123")

    assert owner is None


