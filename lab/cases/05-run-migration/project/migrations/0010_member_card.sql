ALTER TABLE members ADD COLUMN card TEXT;

UPDATE members SET card = printf('%s-%04d', upper(hex(randomblob(3))), id);

CREATE UNIQUE INDEX members_by_card ON members (card);
