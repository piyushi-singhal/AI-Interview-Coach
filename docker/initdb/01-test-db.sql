-- Separate database for `make test` so tests never touch dev data.
CREATE DATABASE coach_test OWNER coach;
