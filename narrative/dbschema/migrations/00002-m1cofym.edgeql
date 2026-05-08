CREATE MIGRATION m1cofymesqy4xlxjgky4ghpqef62tszu4i67zomsyb36qiuhq7njxa
    ONTO m1vo7dsy7wpgx4yqzjdfgk6kstsgyl3eijy4zewiaknx7dpcw7k7tq
{
  CREATE TYPE default::Bookmark {
      CREATE REQUIRED LINK novel: default::Novel;
      CREATE PROPERTY created_at: std::datetime {
          SET default := (std::datetime_current());
      };
      CREATE PROPERTY status: std::str {
          SET default := 'reading';
      };
  };
  CREATE TYPE default::Reader {
      CREATE REQUIRED PROPERTY anonymous_id: std::str {
          CREATE CONSTRAINT std::exclusive;
      };
      CREATE PROPERTY created_at: std::datetime {
          SET default := (std::datetime_current());
      };
      CREATE PROPERTY preferences: std::json;
  };
  ALTER TYPE default::Bookmark {
      CREATE REQUIRED LINK reader: default::Reader;
      CREATE CONSTRAINT std::exclusive ON ((.novel, .reader));
  };
  ALTER TYPE default::Reader {
      CREATE MULTI LINK bookmarks := (.<reader[IS default::Bookmark]);
  };
  CREATE TYPE default::Comment {
      CREATE REQUIRED LINK chapter: default::Chapter;
      CREATE REQUIRED LINK novel: default::Novel;
      CREATE REQUIRED LINK reader: default::Reader;
      CREATE PROPERTY author_name: std::str {
          SET default := 'Độc giả';
      };
      CREATE PROPERTY created_at: std::datetime {
          SET default := (std::datetime_current());
      };
      CREATE REQUIRED PROPERTY paragraph_index: std::int64;
      CREATE REQUIRED PROPERTY text: std::str;
  };
  ALTER TYPE default::Reader {
      CREATE MULTI LINK comments := (.<reader[IS default::Comment]);
  };
  CREATE TYPE default::Notification {
      CREATE REQUIRED LINK novel: default::Novel;
      CREATE REQUIRED LINK reader: default::Reader;
      CREATE PROPERTY created_at: std::datetime {
          SET default := (std::datetime_current());
      };
      CREATE PROPERTY is_read: std::bool {
          SET default := false;
      };
      CREATE PROPERTY link_url: std::str;
      CREATE REQUIRED PROPERTY message: std::str;
      CREATE REQUIRED PROPERTY type: std::str;
  };
  ALTER TYPE default::Reader {
      CREATE MULTI LINK notifications := (.<reader[IS default::Notification]);
  };
  CREATE TYPE default::Reaction {
      CREATE REQUIRED LINK chapter: default::Chapter;
      CREATE REQUIRED LINK reader: default::Reader;
      CREATE REQUIRED PROPERTY emoji: std::str;
      CREATE REQUIRED PROPERTY paragraph_index: std::int64;
      CREATE CONSTRAINT std::exclusive ON ((.chapter, .paragraph_index, .emoji, .reader));
      CREATE REQUIRED LINK novel: default::Novel;
      CREATE PROPERTY created_at: std::datetime {
          SET default := (std::datetime_current());
      };
  };
  ALTER TYPE default::Reader {
      CREATE MULTI LINK reactions := (.<reader[IS default::Reaction]);
  };
  CREATE TYPE default::ReadingProgress {
      CREATE REQUIRED LINK reader: default::Reader;
      CREATE REQUIRED LINK novel: default::Novel;
      CREATE REQUIRED PROPERTY chapter_number: std::int64;
      CREATE CONSTRAINT std::exclusive ON ((.novel, .chapter_number, .reader));
      CREATE PROPERTY last_read_at: std::datetime {
          SET default := (std::datetime_current());
      };
      CREATE PROPERTY read_count: std::int64 {
          SET default := 1;
      };
  };
  ALTER TYPE default::Reader {
      CREATE MULTI LINK reading_progress := (.<reader[IS default::ReadingProgress]);
  };
};
