CREATE MIGRATION m1vo7dsy7wpgx4yqzjdfgk6kstsgyl3eijy4zewiaknx7dpcw7k7tq
    ONTO initial
{
  CREATE FUTURE simple_scoping;
  CREATE TYPE default::Chapter {
      CREATE REQUIRED PROPERTY chapter_number: std::int64;
      CREATE PROPERTY beats: std::json;
      CREATE PROPERTY consistency_score: std::int64;
      CREATE PROPERTY content: std::str;
      CREATE PROPERTY created_at: std::datetime {
          SET default := (std::datetime_current());
      };
      CREATE PROPERTY dramatic_score: std::float64;
      CREATE PROPERTY published_at: std::datetime;
      CREATE PROPERTY recap: std::str;
      CREATE PROPERTY status: std::str {
          SET default := 'draft';
      };
      CREATE PROPERTY title: std::str;
      CREATE PROPERTY word_count: std::int64;
  };
  CREATE TYPE default::WorldTemplate {
      CREATE PROPERTY character_archetypes: std::json;
      CREATE PROPERTY common_mistakes: std::json;
      CREATE PROPERTY created_at: std::datetime {
          SET default := (std::datetime_current());
      };
      CREATE PROPERTY geography: std::json;
      CREATE REQUIRED PROPERTY name: std::str;
      CREATE PROPERTY proven_hooks: std::json;
      CREATE PROPERTY social_structure: std::json;
      CREATE PROPERTY successful_beats: std::json;
      CREATE REQUIRED PROPERTY template_id: std::str {
          CREATE CONSTRAINT std::exclusive;
      };
      CREATE PROPERTY threat_model: std::json;
      CREATE PROPERTY usage_count: std::int64 {
          SET default := 0;
      };
  };
  CREATE TYPE default::Novel {
      CREATE LINK template: default::WorldTemplate;
      CREATE PROPERTY created_at: std::datetime {
          SET default := (std::datetime_current());
      };
      CREATE PROPERTY genre: array<std::str>;
      CREATE REQUIRED PROPERTY slug: std::str {
          CREATE CONSTRAINT std::exclusive;
      };
      CREATE PROPERTY status: std::str {
          SET default := 'active';
      };
      CREATE REQUIRED PROPERTY title: std::str;
      CREATE PROPERTY total_chapters_planned: std::int64;
  };
  ALTER TYPE default::Chapter {
      CREATE REQUIRED LINK novel: default::Novel;
      CREATE CONSTRAINT std::exclusive ON ((.novel, .chapter_number));
  };
  ALTER TYPE default::Novel {
      CREATE MULTI LINK chapters := (.<novel[IS default::Chapter]);
  };
  CREATE TYPE default::PipelineRun {
      CREATE REQUIRED LINK chapter: default::Chapter;
      CREATE PROPERTY created_at: std::datetime {
          SET default := (std::datetime_current());
      };
      CREATE PROPERTY duration_ms: std::int64;
      CREATE PROPERTY input_hash: std::str;
      CREATE REQUIRED PROPERTY node_name: std::str;
      CREATE PROPERTY output_summary: std::json;
      CREATE PROPERTY status: std::str;
  };
  CREATE TYPE default::QualityReport {
      CREATE REQUIRED LINK chapter: default::Chapter;
      CREATE PROPERTY created_at: std::datetime {
          SET default := (std::datetime_current());
      };
      CREATE REQUIRED PROPERTY critic_name: std::str;
      CREATE PROPERTY issues: std::json;
      CREATE REQUIRED PROPERTY max_score: std::float64;
      CREATE PROPERTY passed: std::bool;
      CREATE REQUIRED PROPERTY score: std::float64;
  };
  CREATE TYPE default::Character {
      CREATE REQUIRED LINK novel: default::Novel;
      CREATE REQUIRED PROPERTY name: std::str;
      CREATE CONSTRAINT std::exclusive ON ((.novel, .name));
      CREATE PROPERTY core_traits: std::json;
      CREATE PROPERTY created_at: std::datetime {
          SET default := (std::datetime_current());
      };
      CREATE PROPERTY description: std::str;
      CREATE PROPERTY is_alive: std::bool {
          SET default := true;
      };
      CREATE PROPERTY physical_state: std::str {
          SET default := 'healthy';
      };
      CREATE PROPERTY psychological_state: std::str {
          SET default := 'stable';
      };
      CREATE PROPERTY role: std::str;
  };
  CREATE TYPE default::CharacterMemory {
      CREATE REQUIRED LINK character: default::Character;
      CREATE REQUIRED PROPERTY chapter_created: std::int64;
      CREATE PROPERTY created_at: std::datetime {
          SET default := (std::datetime_current());
      };
      CREATE REQUIRED PROPERTY description: std::str;
      CREATE PROPERTY emotional_weight: std::float64;
      CREATE PROPERTY event_type: std::str;
      CREATE PROPERTY is_active: std::bool {
          SET default := true;
      };
      CREATE REQUIRED PROPERTY memory_type: std::str;
      CREATE PROPERTY sensory_anchor: std::str;
  };
  ALTER TYPE default::Character {
      CREATE MULTI LINK memories := (.<character[IS default::CharacterMemory]);
  };
  ALTER TYPE default::Novel {
      CREATE MULTI LINK characters := (.<novel[IS default::Character]);
  };
  CREATE TYPE default::Relationship {
      CREATE REQUIRED LINK character_a: default::Character;
      CREATE REQUIRED LINK character_b: default::Character;
      CREATE CONSTRAINT std::exclusive ON ((.character_a, .character_b));
      CREATE PROPERTY attraction: std::float64 {
          SET default := 0.0;
      };
      CREATE PROPERTY created_at: std::datetime {
          SET default := (std::datetime_current());
      };
      CREATE PROPERTY dependency: std::float64 {
          SET default := 0.0;
      };
      CREATE PROPERTY fear: std::float64 {
          SET default := 0.0;
      };
      CREATE PROPERTY last_interaction_chapter: std::int64;
      CREATE PROPERTY resentment: std::float64 {
          SET default := 0.0;
      };
      CREATE PROPERTY trust: std::float64 {
          SET default := 0.5;
      };
  };
  CREATE TYPE default::WorldState {
      CREATE REQUIRED LINK novel: default::Novel;
      CREATE REQUIRED PROPERTY chapter_number: std::int64;
      CREATE CONSTRAINT std::exclusive ON ((.novel, .chapter_number));
      CREATE PROPERTY casualty_list: std::json;
      CREATE PROPERTY created_at: std::datetime {
          SET default := (std::datetime_current());
      };
      CREATE PROPERTY current_time: std::str;
      CREATE PROPERTY faction_relations: std::json;
      CREATE PROPERTY known_threats: std::json;
      CREATE PROPERTY location_status: std::json;
      CREATE PROPERTY supply_inventory: std::json;
      CREATE PROPERTY weather: std::str;
  };
};
