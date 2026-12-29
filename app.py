
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from modules.auth import register_user, login_user

from modules.notifications import (
    get_notifications,
    get_unread_count,
    mark_notification_read,
    mark_all_notifications_read
)


# ==========================================
# PART 1: PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="Expense Intelligence",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="expanded"
)

BASE_DIR = Path(__file__).resolve().parent
CSS_PATH = BASE_DIR / "assets" / "style.css"


# ==========================================
# PART 2: LOAD CSS
# ==========================================

def load_css():

    if CSS_PATH.exists():

        css = CSS_PATH.read_text(encoding="utf-8")

        st.markdown(
            f"<style>{css}</style>",
            unsafe_allow_html=True
        )

    else:
        st.warning("CSS file not found: assets/style.css")


load_css()


# ==========================================
# PART 3: SESSION STATE
# ==========================================

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

if "user" not in st.session_state:
    st.session_state.user = None

if "auth_page" not in st.session_state:
    st.session_state.auth_page = "Login"

if "notification_sound_enabled" not in st.session_state:
    st.session_state.notification_sound_enabled = True


# ==========================================
# PART 4: NOTIFICATION SOUND
# ==========================================

def play_notification_sound():

    components.html(
        """
        <script>
        (() => {
            try {
                const AudioContext =
                    window.AudioContext ||
                    window.webkitAudioContext;

                if (!AudioContext) return;

                const audio = new AudioContext();

                const notes = [
                    { frequency: 880, start: 0, duration: 0.16 },
                    { frequency: 1174.66, start: 0.17, duration: 0.22 }
                ];

                notes.forEach(note => {

                    const oscillator = audio.createOscillator();
                    const gain = audio.createGain();

                    oscillator.type = "sine";
                    oscillator.frequency.value = note.frequency;

                    gain.gain.setValueAtTime(
                        0.0001,
                        audio.currentTime + note.start
                    );

                    gain.gain.exponentialRampToValueAtTime(
                        0.12,
                        audio.currentTime + note.start + 0.025
                    );

                    gain.gain.exponentialRampToValueAtTime(
                        0.0001,
                        audio.currentTime + note.start + note.duration
                    );

                    oscillator.connect(gain);
                    gain.connect(audio.destination);

                    oscillator.start(
                        audio.currentTime + note.start
                    );

                    oscillator.stop(
                        audio.currentTime + note.start + note.duration
                    );

                });

                setTimeout(() => audio.close(), 1000);

            } catch (error) {
                // Sound may be blocked by browser autoplay settings.
            }
        })();
        </script>
        """,
        height=0
    )


def show_test_sound_button():

    components.html(
        """
        <div style="
            font-family: Arial, sans-serif;
            padding: 3px;
        ">

            <button id="testSoundButton" style="
                background: #9865ed;
                color: white;
                border: none;
                border-radius: 8px;
                padding: 9px 16px;
                cursor: pointer;
                font-weight: 600;
                font-size: 13px;
            ">
                ▶ Test Notification Sound
            </button>

            <script>
                const button =
                    document.getElementById("testSoundButton");

                button.addEventListener("click", async () => {

                    try {

                        const AudioContext =
                            window.AudioContext ||
                            window.webkitAudioContext;

                        const audio = new AudioContext();

                        if (audio.state === "suspended") {
                            await audio.resume();
                        }

                        const notes = [
                            { frequency: 880, start: 0, duration: 0.16 },
                            { frequency: 1174.66, start: 0.17, duration: 0.22 }
                        ];

                        notes.forEach(note => {

                            const oscillator = audio.createOscillator();
                            const gain = audio.createGain();

                            oscillator.type = "sine";
                            oscillator.frequency.value = note.frequency;

                            gain.gain.setValueAtTime(
                                0.0001,
                                audio.currentTime + note.start
                            );

                            gain.gain.exponentialRampToValueAtTime(
                                0.12,
                                audio.currentTime + note.start + 0.025
                            );

                            gain.gain.exponentialRampToValueAtTime(
                                0.0001,
                                audio.currentTime + note.start + note.duration
                            );

                            oscillator.connect(gain);
                            gain.connect(audio.destination);

                            oscillator.start(
                                audio.currentTime + note.start
                            );

                            oscillator.stop(
                                audio.currentTime + note.start + note.duration
                            );

                        });

                        setTimeout(() => audio.close(), 1000);

                    } catch (error) {
                        button.textContent = "Sound unavailable";
                    }

                });
            </script>

        </div>
        """,
        height=55
    )


# ==========================================
# PART 5: LEFT SIDE BRANDING
# ==========================================

def show_branding():

    st.html("""
    <div style="
        padding: 35px 25px;
        min-height: 580px;
    ">

        <h1 style="
            font-size: 42px;
            font-weight: 800;
            color: #ffffff;
            line-height: 1.2;
        ">
            ✦ EXPENSE<br>
            INTELLIGENCE
        </h1>

        <h2 style="
            color: #d4c5f7;
            font-size: 25px;
            margin-top: 25px;
        ">
            Your Money.<br>
            Your Decisions.<br>
            Your Future.
        </h2>

        <p style="
            color: #b9aec9;
            font-size: 16px;
            line-height: 1.7;
            margin-top: 25px;
        ">
            Take control of your daily spending,
            build better habits and make smarter
            financial decisions with AI.
        </p>

        <div style="
            margin-top: 35px;
            color: #d4c5f7;
            line-height: 2.2;
        ">
            ✦ Smart Expense Tracking<br>
            ✦ Intelligent Budget Planning<br>
            ✦ AI-Powered Spending Insights
        </div>

        <p style="
            margin-top: 35px;
            color: #ff806e;
            font-weight: 600;
        ">
            SMART FINANCE MANAGEMENT
        </p>

    </div>
    """)


# ==========================================
# PART 6: LOGIN PAGE
# ==========================================

def show_login():

    st.html("""
    <h2 style="color: #d4c5f7;">
        START YOUR JOURNEY
    </h2>
    """)

    st.markdown("## Welcome Back!")
    st.write("Login to access your financial dashboard.")

    with st.form("login_form"):

        email = st.text_input(
            "Email Address",
            placeholder="Enter your email"
        )

        password = st.text_input(
            "Password",
            type="password",
            placeholder="Enter your password"
        )

        submitted = st.form_submit_button(
            "Login",
            use_container_width=True
        )

        if submitted:

            if not email or not password:

                st.error(
                    "Please enter both email and password."
                )

            else:

                user = login_user(email, password)

                if user:

                    st.session_state.logged_in = True
                    st.session_state.user = user

                    st.success("Login successful!")
                    st.rerun()

                else:

                    st.error("Invalid email or password.")

    st.write("---")
    st.write("Don't have an account?")

    if st.button(
        "Create New Account",
        use_container_width=True
    ):

        st.session_state.auth_page = "Register"
        st.rerun()


# ==========================================
# PART 7: REGISTER PAGE
# ==========================================

def show_register():

    st.markdown(
        """
        <h2 style="color: #d4c5f7;">
            CREATE YOUR ACCOUNT
        </h2>
        """,
        unsafe_allow_html=True
    )

    st.markdown("## Join Expense Intelligence")
    st.write("Create an account to manage your finances.")

    with st.form("register_form"):

        full_name = st.text_input(
            "Full Name",
            placeholder="Enter your full name"
        )

        email = st.text_input(
            "Email Address",
            placeholder="Enter your email"
        )

        password = st.text_input(
            "Create Password",
            type="password",
            placeholder="Create a password"
        )

        confirm_password = st.text_input(
            "Confirm Password",
            type="password",
            placeholder="Confirm your password"
        )

        submitted = st.form_submit_button(
            "Register",
            use_container_width=True
        )

        if submitted:

            if not full_name or not email or not password or not confirm_password:

                st.error("Please fill in all fields.")

            elif password != confirm_password:

                st.error("Passwords do not match.")

            elif len(password) < 8:

                st.error(
                    "Password must contain at least 8 characters."
                )

            else:

                success, message = register_user(
                    full_name,
                    email,
                    password
                )

                if success:

                    st.success(message)
                    st.session_state.auth_page = "Login"
                    st.rerun()

                else:

                    st.error(message)

    st.write("---")
    st.write("Already have an account?")

    if st.button(
        "Back to Login",
        use_container_width=True
    ):

        st.session_state.auth_page = "Login"
        st.rerun()


# ==========================================
# PART 8: AUTHENTICATION LAYOUT
# ==========================================

def show_auth_page():

    left_column, right_column = st.columns(
        [1.1, 0.9],
        gap="large"
    )

    with left_column:
        show_branding()

    with right_column:

        st.markdown(
            """
            <div style="
                background: #241c32;
                padding: 25px;
                border-radius: 18px;
                border: 1px solid rgba(212, 197, 247, 0.16);
            ">
            """,
            unsafe_allow_html=True
        )

        if st.session_state.auth_page == "Login":
            show_login()

        else:
            show_register()

        st.markdown("</div>", unsafe_allow_html=True)


# ==========================================
# PART 9: LOGOUT
# ==========================================

def logout():

    st.session_state.logged_in = False
    st.session_state.user = None
    st.session_state.auth_page = "Login"

    # Reset notification tracking for next login.
    st.session_state.pop("last_notification_id", None)
    st.session_state.pop("notification_tracking_user", None)

    st.rerun()


# ==========================================
# PART 10: SIDEBAR
# ==========================================

def show_sidebar(user):

    with st.sidebar:

        st.markdown(
            """
            <div style="
                text-align: center;
                padding: 15px 5px;
                color: #ffffff;
                font-size: 22px;
                font-weight: 800;
            ">
                ✦ EXPENSE<br>
                INTELLIGENCE
            </div>
            """,
            unsafe_allow_html=True
        )

        st.write("---")

        st.write(f"Welcome, {user['full_name']}")

        st.write("---")

        if st.button(
            "Logout",
            use_container_width=True
        ):
            logout()


# ==========================================
# PART 11: NOTIFICATION CENTER
# ==========================================

def show_notification_center(user):

    user_id = user["user_id"]

    unread_count = get_unread_count(user_id)

    notifications = get_notifications(
        user_id,
        limit=20
    )

    # --------------------------------------
    # Detect newly created notifications
    # --------------------------------------

    latest_notification_id = (
        int(notifications[0]["notification_id"])
        if notifications
        else 0
    )

    tracking_user = st.session_state.get(
        "notification_tracking_user"
    )

    if tracking_user != user_id:

        # First load for this user:
        # Existing notifications must not trigger sound.

        st.session_state.notification_tracking_user = user_id

        st.session_state.last_notification_id = (
            latest_notification_id
        )

        new_notification_detected = False

    else:

        previous_notification_id = st.session_state.get(
            "last_notification_id",
            latest_notification_id
        )

        new_notification_detected = (
            latest_notification_id > previous_notification_id
        )

        st.session_state.last_notification_id = (
            latest_notification_id
        )

    # Play sound only when a new notification is detected.

    if (
        new_notification_detected
        and st.session_state.notification_sound_enabled
    ):

        play_notification_sound()

    # --------------------------------------
    # Notification popover
    # --------------------------------------

    with st.popover(
        f"🔔 {unread_count}",
        use_container_width=False
    ):

        st.markdown("""
        <style>
        div[data-testid="stPopover"] h3 {
            color: #d4c5f7 !important;
        }

        div[data-testid="stPopover"] p,
        div[data-testid="stPopover"] label {
            color: #f8f5ff !important;
        }

        .notification-card {
            background: #302541;
            border: 1px solid rgba(185, 154, 255, 0.30);
            border-radius: 12px;
            padding: 14px;
            margin: 10px 0;
        }

        .notification-title {
            color: #d4c5f7 !important;
            font-size: 16px;
            font-weight: 700;
            margin-bottom: 9px;
        }

        .notification-message {
            color: #ffffff !important;
            font-size: 14px;
            line-height: 1.6;
            margin-bottom: 10px;
        }

        .notification-meta {
            color: #c5b9d8 !important;
            font-size: 12px;
        }

        .notification-unread {
            border-left: 4px solid #9865ed;
        }
        </style>
        """, unsafe_allow_html=True)

        st.markdown("### 🔔 Notification Center")

        st.markdown(
            f"**You have {unread_count} unread notification(s).**"
        )

        st.divider()

        # Sound settings

        st.markdown("#### 🔊 Notification Sound")

        st.checkbox(
            "Enable notification sound",
            key="notification_sound_enabled"
        )

        show_test_sound_button()

        st.caption(
            "A soft chime plays when a new notification is detected."
        )

        st.divider()

        if unread_count > 0:

            if st.button(
                "✓ Mark All as Read",
                key="mark_all_notifications_read"
            ):

                success = mark_all_notifications_read(user_id)

                if success:
                    st.rerun()
                else:
                    st.error("Unable to update notifications.")

        if not notifications:

            st.info("You don't have any notifications yet.")

        else:

            for notification in notifications:

                is_read = bool(notification["is_read"])

                card_class = (
                    "notification-card notification-unread"
                    if not is_read
                    else "notification-card"
                )

                st.html(
                    f"""
                    <div class="{card_class}">
                        <div class="notification-title">
                            {"🔵 " if not is_read else "✦ "}
                            {notification["title"]}
                        </div>

                        <div class="notification-message">
                            {notification["message"]}
                        </div>

                        <div class="notification-meta">
                            {notification["notification_type"]}
                            &nbsp; • &nbsp;
                            {notification["created_at"]}
                        </div>
                    </div>
                    """
                )

                if not is_read:

                    if st.button(
                        "✓ Mark as Read",
                        key=f"read_{notification['notification_id']}"
                    ):

                        success = mark_notification_read(
                            user_id,
                            notification["notification_id"]
                        )

                        if success:
                            st.rerun()
                        else:
                            st.error(
                                "Unable to update notification."
                            )


# ==========================================
# PART 12: APPLICATION NAVIGATION
# ==========================================

def show_application():

    user = st.session_state.user

    show_sidebar(user)

    header_col, notification_col = st.columns(
        [8, 1]
    )

    with header_col:

        st.html("""
<div style="padding: 8px 0 15px 0;">

    <div style="
        color: #b99aff;
        font-size: 12px;
        font-weight: 700;
        letter-spacing: 2px;
    ">
        ✦ EXPENSE INTELLIGENCE
    </div>

    <div style="
        color: #f8f5ff;
        font-size: 23px;
        font-weight: 800;
    ">
        Financial Dashboard
    </div>

</div>
""")

    with notification_col:

        show_notification_center(user)

    st.divider()

    pages = [

        st.Page(
            str(BASE_DIR / "pages" / "Overview.py"),
            title="Overview",
            icon="🏠",
            default=True
        ),

        st.Page(
            str(BASE_DIR / "pages" / "Budget_Savings.py"),
            title="Budget & Savings",
            icon="🎯"
        ),

        st.Page(
            str(BASE_DIR / "pages" / "Add_Transaction.py"),
            title="Add Transaction",
            icon="➕"
        ),

        st.Page(
            str(BASE_DIR / "pages" / "Transactions.py"),
            title="Transactions",
            icon="💳"
        ),

        st.Page(
            str(BASE_DIR / "pages" / "Receipt_Scanner.py"),
            title="Receipt Scanner",
            icon="🧾"
        ),

        st.Page(
            str(BASE_DIR / "pages" / "Group_Expenses.py"),
            title="Group Expenses",
            icon="👥"
        ),

        st.Page(
            str(BASE_DIR / "pages" / "AI_Insights.py"),
            title="AI Insights",
            icon="🤖"
        ),

        st.Page(
            str(BASE_DIR / "pages" / "Reports.py"),
            title="Reports",
            icon="📊"
        )

    ]

    navigation = st.navigation(
        pages,
        position="sidebar"
    )

    navigation.run()


# ==========================================
# PART 13: MAIN APPLICATION
# ==========================================

if st.session_state.logged_in:

    show_application()

else:

    auth_navigation = st.navigation(
        [
            st.Page(
                show_auth_page,
                title="Login",
                icon="🔐",
                url_path="login"
            )
        ],
        position="hidden"
    )

    auth_navigation.run()
