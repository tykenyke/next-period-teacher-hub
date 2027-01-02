CREATE TABLE neis_live (
  id TEXT PRIMARY KEY,
  created INTEGER NOT NULL,
  job TEXT,
  taken INTEGER NOT NULL DEFAULT 0,
  reply TEXT
);
