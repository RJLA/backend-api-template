from yoyo import step

__depends__: list[str] = []

steps = [
    step(
        apply="""
        CREATE TABLE users (
            id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            email       VARCHAR(255) UNIQUE NOT NULL,
            full_name   VARCHAR(255) NOT NULL,
            hashed_password VARCHAR(255) NOT NULL,
            is_active   BOOLEAN NOT NULL DEFAULT true,
            created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );

        CREATE TABLE refresh_tokens (
            id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            user_id     UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            token_hash  VARCHAR(255) UNIQUE NOT NULL,
            expires_at  TIMESTAMPTZ NOT NULL,
            created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );

        CREATE INDEX idx_refresh_tokens_user_id   ON refresh_tokens(user_id);
        CREATE INDEX idx_refresh_tokens_token_hash ON refresh_tokens(token_hash);
        """,
        rollback="""
        DROP TABLE IF EXISTS refresh_tokens;
        DROP TABLE IF EXISTS users;
        """,
    )
]
