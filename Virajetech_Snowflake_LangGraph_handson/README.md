# Snowflake + LangGraph Data Analyst (Virajetech hands-on)

Ask a question in plain English. The app writes SQL, runs it, and answers.

## Run it
| File | What it does | Cost |
| --- | --- | --- |
| run_handson.bat | Tests, then the app in MOCK mode. Fixed answers, local data. | Free |
| run_handson_aws.bat | LIVE mode with Snowflake and Groq. | Credits / tokens |
| run_tests.bat | Code check and all tests. | Free |

The app opens on http://localhost:3333.

## LIVE mode, first time
1. Copy `.env.example` to `.env`. Fill in your values. Never share this file.
2. Set `SNOWFLAKE_ROLE` to a role that can create a database, for setup only.
3. Run `.venv\Scripts\python app\setup_db.py`. This REPLACES CUSTOMERS, PRODUCTS, ORDERS.
4. Run `sql\read_only_role.sql` in Snowsight. Set `SNOWFLAKE_ROLE=ECOM_READER`.
5. Double click `run_handson_aws.bat`.

Snowflake is ending password-only sign-in. Use a key file or a programmatic access token.

## Cleanup
Run `sql\cleanup.sql` in Snowsight. It deletes the hands-on database.

## Not tested
The live Snowflake and Groq calls, and the .bat files on Windows.
