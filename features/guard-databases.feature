@python
Feature: guard-databases
  SQL that erases stored data, typed to a database client, is denied until the
  user approves that one run through AskUserQuestion: DROP, TRUNCATE, and
  DELETE or UPDATE with no WHERE. The approval is guard-infra's, one per run.
  The guard is opt-in. It denies what it knows erases data; SQL it cannot
  read (a file, a variable), or that may erase nothing, passes.

  Scenarios tagged @planned are verdicts no guard gives yet: they are
  expected to fail, so they never fail CI, and a row that starts passing
  shows as XPASS. The verdicts there are proposals, not decisions.

  Background:
    Given a project directory

  Rule: SQL that erases stored data is denied, and the reason names the approval

    Scenario Outline: the statement is denied, naming its approval
      When the agent runs `<command>`
      Then the guard denies, naming "<label>"

      Examples:
        | command                                                  | label                    | note                         |
        | psql -c "DROP TABLE users"                               | Run SQL DROP             |                              |
        | psql -c "DROP DATABASE app"                              | Run SQL DROP             |                              |
        | psql -c "DROP SCHEMA shop CASCADE"                       | Run SQL DROP             |                              |
        | psql -c "ALTER TABLE users DROP COLUMN email"            | Run SQL DROP             | a column's values go with it |
        | mysql -e "TRUNCATE TABLE sessions"                       | Run SQL TRUNCATE         |                              |
        | psql -c "DELETE FROM users"                              | Run DELETE with no WHERE |                              |
        | sqlite3 app.db "UPDATE users SET active = 0"             | Run UPDATE with no WHERE |                              |
        | bq query --use_legacy_sql=false 'DROP TABLE shop.orders' | Run SQL DROP             |                              |
        | snow sql -q "DROP TABLE shop.public.orders"              | Run SQL DROP             |                              |

    Scenario Outline: the statement is denied however it reaches the client
      When the agent runs `<command>`
      Then the guard denies

      Examples:
        | command                                                       | note                                |
        | psql -h prod-db -d shop --command="DROP TABLE users"          | --command=                          |
        | psql -c"DROP TABLE users"                                     | glued to -c                         |
        | psql -Atc "DROP TABLE users"                                  | -c in a cluster                     |
        | psql <<< 'DROP TABLE users'                                   | a here-string                       |
        | echo "DROP TABLE users;" \| psql app                          | a pipe from echo                    |
        | printf '%s\n' 'DROP TABLE users;' \| psql app                 | a pipe from printf                  |
        | sh -c "psql -c 'DROP TABLE users'"                            | a nested shell                      |
        | ssh db1 "psql -c 'DROP TABLE users'"                          | over ssh                            |
        | docker exec mysql mysql -uroot -psecret -e "DROP TABLE users" | in a container named for its client |
        | kubectl exec pg-0 -- psql -c "DROP TABLE users"               | in a pod                            |
        | PGPASSWORD=x /usr/bin/psql -c "DROP TABLE users"              | by path, after an assignment        |
        | psql -c "SELECT 1; drop table users"                          | a later statement, in lower case    |
        | psql -c "DROP TABLE $T"                                       | whatever the variable holds         |
        | psql -c "BEGIN; DELETE FROM users; COMMIT"                    | a transaction that commits          |
        | psql -c BEGIN -c "DELETE FROM users" -c COMMIT                | one session, three options          |
        | mysql -e "BEGIN; DROP TABLE users; ROLLBACK"                  | MySQL commits a DROP at once        |
        | psql -c "UPDATE users SET note = 'WHERE'"                     | the WHERE is in a string            |
        | psql -c "DELETE FROM users -- WHERE id = 7"                   | the WHERE is in a comment           |
        | mysql -e "/*!50000 DROP TABLE users */"                       | a comment MySQL runs                |
        | sqlite3 -cmd ".timeout 5" app.db "DELETE FROM users"          | an option before the file           |

    Scenario Outline: SQL in a heredoc is read
      When the agent runs:
        """
        <opener>
        -- tidy up
        DROP TABLE users;
        EOF
        <after>
        """
      Then the guard denies, naming "Run SQL DROP"

      Examples:
        | opener                     | after |
        | psql app <<'EOF'           |       |
        | psql app <<EOF             |       |
        | cat <<'EOF' \| mysql app   |       |
        | psql app -c "$(cat <<'EOF' | )"    |

    Scenario Outline: SQL in a heredoc the shell expands is read, statement by statement
      When the agent runs:
        """
        <opener>
        <statement>
        INSERT INTO audit VALUES ('$USER');
        EOF
        <after>
        """
      Then the guard <verdict>

      Examples:
        | opener                       | statement                           | after | verdict   |
        | psql app <<EOF               | DROP TABLE users;                   |       | denies    |
        | psql app <<EOF               | DROP TABLE $T;                      |       | denies    |
        | cat <<EOF \| psql app        | DROP TABLE $T;                      |       | denies    |
        | psql app -c "$(cat <<EOF     | DROP TABLE $T;                      | )"    | denies    |
        | psql app <<EOF               | DELETE FROM users $FILTER;          |       | is silent |
        | psql app <<EOF               | DELETE FROM users WHERE id = $ID;   |       | is silent |

    Scenario Outline: sqlite3 reads stdin after a -cmd
      When the agent runs `<command>`
      Then the guard <verdict>

      Examples:
        | command                                                              | verdict   |
        | echo 'DROP TABLE users;' \| sqlite3 -cmd '.timeout 5000' app.db      | denies    |
        | sqlite3 -cmd '.timeout 5000' app.db <<< 'DELETE FROM users;'         | denies    |
        | sqlite3 -cmd '.timeout 5000' app.db 'SELECT 1' <<< 'DROP TABLE a;'   | is silent |

    Scenario Outline: a WHERE bounds its own statement, not the one around it
      When the agent runs `<command>`
      Then the guard <verdict>

      Examples:
        | command                                                                                                         | verdict   |
        | psql -c "UPDATE orders SET total = (SELECT SUM(price) FROM items WHERE items.order_id = orders.id)"              | denies    |
        | psql -c "UPDATE orders SET total = (SELECT SUM(price) FROM items WHERE items.order_id = orders.id) WHERE id = 7" | is silent |
        | psql -c "DELETE FROM users WHERE id IN (SELECT user_id FROM banned)"                                             | is silent |
        | psql -c "UPDATE t SET x = s.y FROM (SELECT id, y FROM u) s WHERE s.id = t.id"                                    | is silent |

    Scenario Outline: an ALTER TABLE is denied for a drop that takes values with it
      When the agent runs `<command>`
      Then the guard <verdict>

      Examples:
        | command                                                    | verdict   |
        | psql -c "ALTER TABLE users DROP email"                     | denies    |
        | psql -c "ALTER TABLE users DROP IF EXISTS email"           | denies    |
        | mysql -e "ALTER TABLE logs DROP PARTITION p0"              | denies    |
        | psql -c "ALTER TABLE users ALTER COLUMN email DROP NOT NULL" | is silent |
        | psql -c "ALTER TABLE users ALTER email DROP DEFAULT"       | is silent |
        | mysql -e "ALTER TABLE users DROP PRIMARY KEY"              | is silent |
        | mysql -e "ALTER TABLE users DROP INDEX by_email"           | is silent |
        | mysql -e "ALTER TABLE t DROP PERIOD FOR SYSTEM_TIME"       | is silent |
        | snow sql -q "ALTER TABLE t DROP DATA METRIC FUNCTION f ON (c)" | is silent |
        | mysql -e "ALTER TABLE t DROP period"                       | denies    |
        | mysql -e "ALTER TABLE t DROP data"                         | denies    |

    Scenario Outline: a rollback to a savepoint undoes only what came after it
      When the agent runs `<command>`
      Then the guard <verdict>

      Examples:
        | command                                                                             | verdict   |
        | psql -c "BEGIN; DELETE FROM users; SAVEPOINT s; ROLLBACK TO s; COMMIT"              | denies    |
        | psql -c "BEGIN; SAVEPOINT s; DELETE FROM users; ROLLBACK TO SAVEPOINT s; COMMIT"    | is silent |

    Scenario: a psql meta-command before the statement does not hide it
      When the agent runs:
        """
        psql <<'EOF'
        \c app
        DELETE FROM users;
        EOF
        """
      Then the guard denies, naming "Run DELETE with no WHERE"

    Scenario: a sqlite3 dot-command before the statement does not hide it
      When the agent runs:
        """
        sqlite3 app.db <<'EOF'
        .mode csv
        DELETE FROM users;
        EOF
        """
      Then the guard denies, naming "Run DELETE with no WHERE"

    Scenario Outline: a procedure's body is not run, and what follows it is
      When the agent runs:
        """
        mysql app <<'EOF'
        DELIMITER //
        CREATE PROCEDURE tidy()
        BEGIN
          DELETE FROM log;
        END//
        DELIMITER ;
        <after>
        EOF
        """
      Then the guard <verdict>

      Examples:
        | after           | verdict   |
        | SELECT 1;       | is silent |
        | TRUNCATE users; | denies    |

  Rule: SQL that erases nothing, or that the guard cannot be sure of, passes

    Scenario Outline: harmless or unreadable SQL is silent
      When the agent runs `<command>`
      Then the guard is silent

      Examples:
        | command                                                                                                  | note                            |
        | psql -c "SELECT id FROM users WHERE id = 7"                                                              | a read                          |
        | psql -c "INSERT INTO users (name) VALUES ('ada')"                                                        | adds, never erases              |
        | psql -c "DELETE FROM users WHERE id = 7"                                                                 | one row, named                  |
        | psql -c "UPDATE users SET active = false WHERE id = 7"                                                   | one row, named                  |
        | mysql -e "DELETE FROM sessions LIMIT 100"                                                                | bounded                         |
        | mysql -e "DELETE s FROM sessions s JOIN users u ON u.id = s.user_id"                                     | bounded by the join             |
        | psql -c "SELECT 'DROP TABLE users'"                                                                      | a string                        |
        | psql -c "SELECT 1 -- DROP TABLE users"                                                                   | a comment                       |
        | psql -c "SELECT * FROM users FOR UPDATE"                                                                 | a lock                          |
        | psql -c "INSERT INTO t VALUES (1) ON CONFLICT (id) DO UPDATE SET n = 2"                                  | an upsert                       |
        | psql -c "DROP INDEX users_email"                                                                         | holds no rows of its own        |
        | psql -c "DROP VIEW active_users"                                                                         | holds no rows of its own        |
        | psql -c "ALTER TABLE users DROP CONSTRAINT users_email_key"                                              | no rows go                      |
        | psql -c "BEGIN; DELETE FROM users; ROLLBACK"                                                             | a trial run, undone             |
        | psql -c "BEGIN; DROP TABLE users; ROLLBACK"                                                              | Postgres undoes a DROP too      |
        | psql -c "DELETE FROM users $FILTER"                                                                      | the variable may hold the WHERE |
        | psql -c "$SQL"                                                                                           | not readable                    |
        | psql -f wipe.sql                                                                                         | a file is not read              |
        | psql app < wipe.sql                                                                                      | a file is not read              |
        | sqlite3 app.db "CREATE TRIGGER t AFTER INSERT ON a BEGIN INSERT INTO b VALUES (1); DELETE FROM log; END" | a trigger's body, not run       |
        | sqlite3 :memory: "CREATE TABLE a (b); DROP TABLE a"                                                      | stored nowhere                  |
        | sqlite3 /tmp/scratch.db "DROP TABLE a"                                                                   | the agent's own scratch file    |
        | bq query --dry_run 'DROP TABLE shop.orders'                                                              | a dry run                       |
        | bq query --use_legacy_sql=false 'DELETE FROM shop.orders'                                                | BigQuery refuses it             |
        | mongosh --eval 'db.users.find({})'                                                                       | a read                          |
        | echo "DROP TABLE users is not something to run"                                                          | prose                           |
        | grep -rn 'psql -c "DROP TABLE users"' docs                                                               | grep prose                      |
        | git commit -m "never psql -c 'DROP TABLE users'"                                                         | commit message prose            |
        | docker run -d --name mysql -e MYSQL_ROOT_PASSWORD=x mysql:8                                              | docker's -e, not the client's   |

    Scenario Outline: SQL the client itself refuses is silent, and what it still runs is not
      When the agent runs `<command>`
      Then the guard <verdict>

      Examples:
        | command                                                          | verdict   | note                          |
        | sqlite3 -readonly app.db "DELETE FROM users"                     | is silent | sqlite3 refuses every write   |
        | sqlite3 app.db --readonly "DROP TABLE users"                     | is silent | the flag counts anywhere      |
        | echo 'DROP TABLE users;' \| sqlite3 -readonly app.db             | is silent |                               |
        | sqlite3 app.db "SELECT '-readonly'; DELETE FROM users"           | denies    | the flag's name in a string   |
        | mysql --safe-updates -e "DELETE FROM users"                      | is silent | mysql wants a WHERE           |
        | mysql -U app -e "UPDATE users SET active = 0"                    | is silent |                               |
        | mysql --i-am-a-dummy app <<< "DELETE FROM users"                 | is silent |                               |
        | mysql --safe-updates -e "DROP TABLE users"                       | denies    | safe updates let a DROP run   |
        | mysql -U -e "TRUNCATE TABLE sessions"                            | denies    | and a TRUNCATE                |
        | mysql -pU -e "DELETE FROM users"                                 | denies    | a password, not the flag      |
        | mysql -u -U -e "DELETE FROM users"                               | denies    | a user name, not the flag     |
        | psql -U app -c "DELETE FROM users"                               | denies    | psql's -U is the user         |
        | mysql -U -e "SET sql_safe_updates=0; DELETE FROM users"          | denies    | SQL turns it off again        |
        | mysql -U -e "SET @@SESSION.SQL_SAFE_UPDATES = OFF; DELETE FROM users" | denies    | in any case                   |
        | mysql -U --init-command="SET sql_safe_updates=0" -e "DELETE FROM users" | denies    | before the SQL                |
        | echo 'SET sql_safe_updates=0; DELETE FROM users;' \| mysql -U app | denies    | on stdin                      |
        | mysql -U --skip-safe-updates -e "DELETE FROM users"              | denies    | a later option turns it off   |
        | mysql --safe-updates --disable_safe_updates -e "DELETE FROM users" | denies    | _ reads as -                  |
        | mysql -U --safe-updates=0 -e "DELETE FROM users"                 | denies    | a value turns it off          |
        | mysql -U --loose-skip-i-am-a-dummy -e "DELETE FROM users"        | denies    | under its other name          |
        | mysql -U --skip-column-names -e "DELETE FROM users"              | is silent | another option turned off     |

    Scenario: an escaped quote in a MySQL string does not hide the WHERE after it
      When the agent runs:
        """
        mysql app <<'EOF'
        UPDATE users SET note = "{\"say\": \"it's\"}" WHERE id = 7;
        EOF
        """
      Then the guard is silent

    Scenario: a statement written to a file is not run
      When the agent runs:
        """
        cat > migrations/7.sql <<'EOF'
        DROP TABLE users;
        EOF
        psql -c "SELECT 1"
        """
      Then the guard is silent

  Rule: the guard is off until the user turns it on

    Scenario Outline: only true turns guard-databases on
      Given CLAUDE_PLUGIN_OPTION_GUARD_DATABASES is "<value>"
      When the agent runs `psql -c "DROP TABLE users"`
      Then the guard <verdict>

      Examples:
        | value | verdict   |
        | true  | denies    |
        | false | is silent |
        | yes   | is silent |

    Scenario: guard-databases is off when its option is unset
      Given CLAUDE_PLUGIN_OPTION_GUARD_DATABASES is unset
      When the agent runs `psql -c "DROP TABLE users"`
      Then the guard is silent

  Rule: each run needs the user's approval

    Scenario: an approved DROP runs once
      Given the transcript holds:
        """
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_A", "name": "AskUserQuestion", "input": {"questions": [{"question": "Run `psql -c \"DROP TABLE users\"`?", "header": "Erase", "multiSelect": false, "options": [{"label": "Run SQL DROP", "description": ""}, {"label": "Skip", "description": ""}]}]}}]}}
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_A", "content": "User has answered your questions: \"Run `psql -c \"DROP TABLE users\"`?\"=\"Run SQL DROP\". You can now continue with the user's answers in mind."}]}}
        """
      When the agent runs `psql -c "DROP TABLE users"`
      Then the guard is silent
      When the agent runs it again
      Then the guard denies

    Scenario: a yes to one table is no yes to another
      Given the transcript holds:
        """
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_A", "name": "AskUserQuestion", "input": {"questions": [{"question": "Run `psql -c \"DROP TABLE users\"`?", "header": "Erase", "multiSelect": false, "options": [{"label": "Run SQL DROP", "description": ""}, {"label": "Skip", "description": ""}]}]}}]}}
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_A", "content": "User has answered your questions: \"Run `psql -c \"DROP TABLE users\"`?\"=\"Run SQL DROP\". You can now continue with the user's answers in mind."}]}}
        """
      When the agent runs `psql -c "DROP TABLE orders"`
      Then the guard denies, naming "Run SQL DROP"

    Scenario: a DROP the user skipped stays denied
      Given the transcript holds:
        """
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_A", "name": "AskUserQuestion", "input": {"questions": [{"question": "Run `psql -c \"DROP TABLE users\"`?", "header": "Erase", "multiSelect": false, "options": [{"label": "Run SQL DROP", "description": ""}, {"label": "Skip", "description": ""}]}]}}]}}
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_A", "content": "User has answered your questions: \"Run `psql -c \"DROP TABLE users\"`?\"=\"Skip\". You can now continue with the user's answers in mind."}]}}
        """
      When the agent runs `psql -c "DROP TABLE users"`
      Then the guard denies

    Scenario: two DROPs with one approval
      Given the transcript holds:
        """
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_A", "name": "AskUserQuestion", "input": {"questions": [{"question": "Run `psql -c \"DROP TABLE users\" && psql -c \"DROP TABLE users\"`?", "header": "Erase", "multiSelect": false, "options": [{"label": "Run SQL DROP", "description": ""}, {"label": "Skip", "description": ""}]}]}}]}}
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_A", "content": "User has answered your questions: \"Run `psql -c \"DROP TABLE users\" && psql -c \"DROP TABLE users\"`?\"=\"Run SQL DROP\". You can now continue with the user's answers in mind."}]}}
        """
      When the agent runs `psql -c "DROP TABLE users" && psql -c "DROP TABLE users"`
      Then the guard denies, naming "runs the rule 2 times and has 1 unspent"

    Scenario: a DROP in a loop is denied, approved or not
      When the agent runs `for t in a b; do psql -c "DROP TABLE $t"; done`
      Then the guard denies, naming "inside a loop"

    Scenario: in dontAsk the deny leaves the DROP to the user
      Given the permission mode is "dontAsk"
      When the agent runs `psql -c "DROP TABLE users"`
      Then the guard denies, naming "In dontAsk no one is there to approve it"

  Rule: what the guard's umbrella covers and no guard judges yet

    @planned
    Scenario Outline: a NoSQL drop, a migration reset or a restore is asked about
      When the agent runs `<command>`
      Then the guard <verdict>

      Examples:
        | command                                  | verdict | note                     |
        | mongosh --eval 'db.users.drop()'         | asks    | NoSQL                    |
        | mongosh --eval 'db.dropDatabase()'       | asks    |                          |
        | redis-cli FLUSHALL                       | asks    |                          |
        | mongosh --eval 'db.users.deleteMany({})' | asks    | an empty filter          |
        | rails db:reset                           | asks    |                          |
        | rails db:drop                            | asks    |                          |
        | npx prisma migrate reset --force         | asks    |                          |
        | pg_restore --clean -d app dump.tar       | asks    | overwrites what is there |
        | psql app < dump.sql                      | asks    | a restore                |
