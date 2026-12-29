
from database.db_connection import get_connection


def get_notifications(user_id, limit=20):

    connection = None
    cursor = None

    try:
        connection = get_connection()

        if connection is None:
            return []

        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT
                notification_id,
                title,
                message,
                notification_type,
                is_read,
                created_at
            FROM notifications
            WHERE user_id = %s
            ORDER BY created_at DESC
            LIMIT %s
            """,
            (user_id, limit)
        )

        return cursor.fetchall()

    except Exception:
        return []

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()


def get_unread_count(user_id):

    connection = None
    cursor = None

    try:
        connection = get_connection()

        if connection is None:
            return 0

        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT COUNT(*)
            FROM notifications
            WHERE user_id = %s
            AND is_read = FALSE
            """,
            (user_id,)
        )

        result = cursor.fetchone()

        return result[0] if result else 0

    except Exception:
        return 0

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()


def create_notification(
    user_id,
    title,
    message,
    notification_type="General"
):

    connection = None
    cursor = None

    try:
        connection = get_connection()

        if connection is None:
            return False

        cursor = connection.cursor()

        cursor.execute(
            """
            INSERT INTO notifications
            (
                user_id,
                title,
                message,
                notification_type
            )
            VALUES (%s, %s, %s, %s)
            """,
            (
                user_id,
                title,
                message,
                notification_type
            )
        )

        connection.commit()
        return True

    except Exception:
        if connection:
            connection.rollback()

        return False

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()


def mark_notification_read(user_id, notification_id):

    connection = None
    cursor = None

    try:
        connection = get_connection()

        if connection is None:
            return False

        cursor = connection.cursor()

        cursor.execute(
            """
            UPDATE notifications
            SET is_read = TRUE
            WHERE notification_id = %s
            AND user_id = %s
            """,
            (notification_id, user_id)
        )

        connection.commit()

        return cursor.rowcount > 0

    except Exception:
        if connection:
            connection.rollback()

        return False

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()


def mark_all_notifications_read(user_id):

    connection = None
    cursor = None

    try:
        connection = get_connection()

        if connection is None:
            return False

        cursor = connection.cursor()

        cursor.execute(
            """
            UPDATE notifications
            SET is_read = TRUE
            WHERE user_id = %s
            AND is_read = FALSE
            """,
            (user_id,)
        )

        connection.commit()
        return True

    except Exception:
        if connection:
            connection.rollback()

        return False

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()
