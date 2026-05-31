"""SQLite database utilities for user and session management."""

import sqlite3
import uuid
import hashlib
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, List, Tuple


class SQLiteDB:
    """SQLite database manager for user and session metadata."""

    def __init__(self, db_path: Optional[str] = None):
        """
        Initialize SQLite database.

        Args:
            db_path: Path to SQLite database file. If None, loads from config.
        """
        if db_path is None:
            from src.utils.config_loader import get_config
            config = get_config()
            db_path = config.config["database"]["sqlite"]["path"]

        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        self.conn = None
        self._connect()
        self._create_tables()

    def _connect(self):
        """Establish database connection."""
        self.conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row  # Return rows as dicts

    def _create_tables(self):
        """Create tables if they don't exist."""
        cursor = self.conn.cursor()

        # Users table with authentication fields
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id TEXT PRIMARY KEY,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                name TEXT NOT NULL,
                created_at TEXT NOT NULL,
                last_active TEXT NOT NULL
            )
        """)

        # Sessions table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                created_at TEXT NOT NULL,
                last_active TEXT NOT NULL,
                message_count INTEGER DEFAULT 0,
                total_tokens INTEGER DEFAULT 0,
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            )
        """)

        self.conn.commit()

    # ========== AUTHENTICATION HELPERS ==========

    def _hash_password(self, password: str) -> str:
        """Hash password using SHA256."""
        return hashlib.sha256(password.encode()).hexdigest()

    # ========== USER OPERATIONS ==========

    def create_user_with_credentials(self, email: str, password: str, name: str) -> str:
        """
        Create new user with credentials.

        Args:
            email: User email
            password: Plain text password
            name: User name

        Returns:
            User ID (UUID)
        """
        cursor = self.conn.cursor()

        user_id = str(uuid.uuid4())
        password_hash = self._hash_password(password)
        created_at = datetime.utcnow().isoformat()

        cursor.execute(
            "INSERT INTO users (user_id, email, password_hash, name, created_at, last_active) VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, email, password_hash, name, created_at, created_at)
        )
        self.conn.commit()

        return user_id

    def authenticate_user(self, email: str, password: str) -> Optional[Tuple[str, str]]:
        """
        Authenticate user with credentials.

        Args:
            email: User email
            password: Plain text password

        Returns:
            Tuple of (user_id, name) if authenticated, None otherwise
        """
        cursor = self.conn.cursor()
        password_hash = self._hash_password(password)

        cursor.execute(
            "SELECT user_id, name FROM users WHERE email = ? AND password_hash = ?",
            (email, password_hash)
        )
        row = cursor.fetchone()

        if row:
            return (row[0], row[1])
        return None

    def email_exists(self, email: str) -> bool:
        """
        Check if email is already registered.

        Args:
            email: User email

        Returns:
            True if email exists, False otherwise
        """
        cursor = self.conn.cursor()
        cursor.execute("SELECT 1 FROM users WHERE email = ?", (email,))
        return cursor.fetchone() is not None

    def create_user(self) -> str:
        """
        Create new user.

        Returns:
            User ID (UUID)
        """
        cursor = self.conn.cursor()

        # Generate user_id
        user_id = str(uuid.uuid4())
        created_at = datetime.utcnow().isoformat()

        # Insert user
        cursor.execute(
            "INSERT INTO users (user_id, created_at, last_active) VALUES (?, ?, ?)",
            (user_id, created_at, created_at)
        )
        self.conn.commit()

        return user_id

    def get_user(self, user_id: str) -> Optional[Dict[str, Any]]:
        """
        Get user by ID.

        Args:
            user_id: User ID

        Returns:
            User dict or None if not found
        """
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
        row = cursor.fetchone()

        if row:
            return dict(row)
        return None

    def update_user_activity(self, user_id: str):
        """
        Update user's last_active timestamp.

        Args:
            user_id: User ID
        """
        cursor = self.conn.cursor()
        last_active = datetime.utcnow().isoformat()

        cursor.execute(
            "UPDATE users SET last_active = ? WHERE user_id = ?",
            (last_active, user_id)
        )
        self.conn.commit()

    # ========== SESSION OPERATIONS ==========

    def create_session(self, user_id: str) -> str:
        """
        Create new session.

        Args:
            user_id: User ID

        Returns:
            Session ID (UUID)
        """
        cursor = self.conn.cursor()

        # Generate session_id
        session_id = str(uuid.uuid4())
        created_at = datetime.utcnow().isoformat()

        # Insert session
        cursor.execute(
            "INSERT INTO sessions (session_id, user_id, created_at, last_active) VALUES (?, ?, ?, ?)",
            (session_id, user_id, created_at, created_at)
        )
        self.conn.commit()

        # Update user activity
        self.update_user_activity(user_id)

        return session_id

    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """
        Get session by ID.

        Args:
            session_id: Session ID

        Returns:
            Session dict or None if not found
        """
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM sessions WHERE session_id = ?", (session_id,))
        row = cursor.fetchone()

        if row:
            return dict(row)
        return None

    def update_session_activity(self, session_id: str, message_count: Optional[int] = None, total_tokens: Optional[int] = None):
        """
        Update session activity and counters.

        Args:
            session_id: Session ID
            message_count: New message count (if provided)
            total_tokens: New total tokens (if provided)
        """
        cursor = self.conn.cursor()
        last_active = datetime.utcnow().isoformat()

        # Build update query dynamically
        updates = ["last_active = ?"]
        params = [last_active]

        if message_count is not None:
            updates.append("message_count = ?")
            params.append(message_count)

        if total_tokens is not None:
            updates.append("total_tokens = ?")
            params.append(total_tokens)

        params.append(session_id)

        query = f"UPDATE sessions SET {', '.join(updates)} WHERE session_id = ?"
        cursor.execute(query, params)
        self.conn.commit()

    def get_user_sessions(self, user_id: str) -> List[Dict[str, Any]]:
        """
        Get all sessions for a user.

        Args:
            user_id: User ID

        Returns:
            List of session dicts, ordered by created_at DESC
        """
        cursor = self.conn.cursor()
        cursor.execute(
            "SELECT * FROM sessions WHERE user_id = ? ORDER BY created_at DESC",
            (user_id,)
        )

        return [dict(row) for row in cursor.fetchall()]

    # ========== UTILITY FUNCTIONS ==========

    def get_users(self, emails: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """
        Get user(s) by email(s) or get all users.

        Args:
            emails: List of emails to fetch. If None, returns all users.

        Returns:
            List of user dictionaries
        """
        cursor = self.conn.cursor()

        if emails:
            # Get specific users by emails
            placeholders = ','.join(['?' for _ in emails])
            cursor.execute(
                f"SELECT * FROM users WHERE email IN ({placeholders})",
                emails
            )
        else:
            # Get all users
            cursor.execute("SELECT * FROM users")

        return [dict(row) for row in cursor.fetchall()]

    def delete_users(self, emails: Optional[List[str]] = None) -> int:
        """
        Delete user(s) by email(s) or delete all users.
        Prompts for confirmation before deleting.
        Also deletes associated sessions (cascade).

        Args:
            emails: List of emails to delete. If None, deletes ALL users.

        Returns:
            Number of users deleted
        """
        cursor = self.conn.cursor()

        # Get users to be deleted
        users = self.get_users(emails)

        if not users:
            print("No users found to delete.")
            return 0

        # Show what will be deleted
        print("\n" + "="*70)
        if emails:
            print(f"WARNING: About to delete {len(users)} user(s):")
            for user in users:
                print(f"  - {user['name']} ({user['email']})")
        else:
            print(f"WARNING: About to delete ALL {len(users)} user(s) from database!")
            for user in users:
                print(f"  - {user['name']} ({user['email']})")

        print("="*70)

        # Confirmation prompt
        confirmation = input("\nType 'delete from db' to confirm: ").strip()

        if confirmation != "delete from db":
            print("Deletion cancelled.")
            return 0

        # Delete sessions first (cascade)
        user_ids = [user['user_id'] for user in users]
        placeholders = ','.join(['?' for _ in user_ids])
        cursor.execute(
            f"DELETE FROM sessions WHERE user_id IN ({placeholders})",
            user_ids
        )
        sessions_deleted = cursor.rowcount

        # Delete users
        if emails:
            email_placeholders = ','.join(['?' for _ in emails])
            cursor.execute(
                f"DELETE FROM users WHERE email IN ({email_placeholders})",
                emails
            )
        else:
            cursor.execute("DELETE FROM users")

        users_deleted = cursor.rowcount

        self.conn.commit()

        print(f"\n✅ Deleted {users_deleted} user(s) and {sessions_deleted} session(s).")
        return users_deleted

    def close(self):
        """Close database connection."""
        if self.conn:
            self.conn.close()
