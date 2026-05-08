module default {
    # World Templates (reusable across novels)
    type WorldTemplate {
        required property template_id -> str {
            constraint exclusive;
        }
        required property name -> str;
        property geography -> json;
        property social_structure -> json;
        property threat_model -> json;
        property successful_beats -> json;
        property common_mistakes -> json;
        property proven_hooks -> json;
        property character_archetypes -> json;
        property usage_count -> int64 {
            default := 0;
        }
        property created_at -> datetime {
            default := datetime_current();
        }
    }

    # Novels
    type Novel {
        required property slug -> str {
            constraint exclusive;
        }
        required property title -> str;
        property genre -> array<str>;
        property total_chapters_planned -> int64;
        property status -> str {
            default := 'active';
        }
        property created_at -> datetime {
            default := datetime_current();
        }
        
        link template -> WorldTemplate;
        multi link characters := .<novel[is Character];
        multi link chapters := .<novel[is Chapter];
    }

    # Characters
    type Character {
        required property name -> str;
        property role -> str;
        property description -> str;
        property core_traits -> json;
        property psychological_state -> str {
            default := 'stable';
        }
        property physical_state -> str {
            default := 'healthy';
        }
        property is_alive -> bool {
            default := true;
        }
        property created_at -> datetime {
            default := datetime_current();
        }
        
        required link novel -> Novel;
        multi link memories := .<character[is CharacterMemory];
        
        constraint exclusive on ((.novel, .name));
    }

    # Character Memories
    type CharacterMemory {
        required property chapter_created -> int64;
        required property memory_type -> str;  # private | public | hidden
        property event_type -> str;  # trauma | bond | secret | loss | decision | discovery
        required property description -> str;
        property emotional_weight -> float64;
        property sensory_anchor -> str;
        property is_active -> bool {
            default := true;
        }
        property created_at -> datetime {
            default := datetime_current();
        }
        
        required link character -> Character;
    }

    # Relationships between characters
    type Relationship {
        required link character_a -> Character;
        required link character_b -> Character;
        property trust -> float64 {
            default := 0.5;
        }
        property fear -> float64 {
            default := 0.0;
        }
        property resentment -> float64 {
            default := 0.0;
        }
        property attraction -> float64 {
            default := 0.0;
        }
        property dependency -> float64 {
            default := 0.0;
        }
        property last_interaction_chapter -> int64;
        property created_at -> datetime {
            default := datetime_current();
        }
        
        constraint exclusive on ((.character_a, .character_b));
    }

    # Chapters
    type Chapter {
        required property chapter_number -> int64;
        property title -> str;
        property content -> str;
        property word_count -> int64;
        property recap -> str;
        property beats -> json;
        property consistency_score -> int64;
        property dramatic_score -> float64;
        property status -> str {
            default := 'draft';
        }
        property published_at -> datetime;
        property created_at -> datetime {
            default := datetime_current();
        }
        
        required link novel -> Novel;
        
        constraint exclusive on ((.novel, .chapter_number));
    }

    # World States per chapter
    type WorldState {
        required property chapter_number -> int64;
        property current_time -> str;
        property weather -> str;
        property location_status -> json;
        property faction_relations -> json;
        property supply_inventory -> json;
        property casualty_list -> json;
        property known_threats -> json;
        property created_at -> datetime {
            default := datetime_current();
        }
        
        required link novel -> Novel;
        
        constraint exclusive on ((.novel, .chapter_number));
    }

    # Quality Reports
    type QualityReport {
        required property critic_name -> str;
        required property score -> float64;
        required property max_score -> float64;
        property issues -> json;
        property passed -> bool;
        property created_at -> datetime {
            default := datetime_current();
        }
        
        required link chapter -> Chapter;
    }

    # Pipeline Run Logs
    type PipelineRun {
        required property node_name -> str;
        property status -> str;
        property input_hash -> str;
        property output_summary -> json;
        property duration_ms -> int64;
        property created_at -> datetime {
            default := datetime_current();
        }
        
        required link chapter -> Chapter;
    }

    # Readers (anonymous tracking via UUID)
    type Reader {
        required property anonymous_id -> str {
            constraint exclusive;
        }
        property preferences -> json;
        property created_at -> datetime {
            default := datetime_current();
        }
        
        multi link reading_progress := .<reader[is ReadingProgress];
        multi link bookmarks := .<reader[is Bookmark];
        multi link comments := .<reader[is Comment];
        multi link reactions := .<reader[is Reaction];
        multi link notifications := .<reader[is Notification];
    }

    # Reading Progress per chapter
    type ReadingProgress {
        required property chapter_number -> int64;
        property last_read_at -> datetime {
            default := datetime_current();
        }
        property read_count -> int64 {
            default := 1;
        }
        
        required link novel -> Novel;
        required link reader -> Reader;
        
        constraint exclusive on ((.novel, .chapter_number, .reader));
    }

    # Comments on paragraphs
    type Comment {
        required property paragraph_index -> int64;
        required property text -> str;
        property author_name -> str {
            default := 'Độc giả';
        }
        property created_at -> datetime {
            default := datetime_current();
        }
        
        required link chapter -> Chapter;
        required link novel -> Novel;
        required link reader -> Reader;
    }

    # Reactions on paragraphs
    type Reaction {
        required property paragraph_index -> int64;
        required property emoji -> str;
        property created_at -> datetime {
            default := datetime_current();
        }
        
        required link chapter -> Chapter;
        required link novel -> Novel;
        required link reader -> Reader;
        
        constraint exclusive on ((.chapter, .paragraph_index, .emoji, .reader));
    }

    # Bookmarks / Library
    type Bookmark {
        property created_at -> datetime {
            default := datetime_current();
        }
        property status -> str {
            default := 'reading';  # reading | completed | dropped
        }
        
        required link novel -> Novel;
        required link reader -> Reader;
        
        constraint exclusive on ((.novel, .reader));
    }

    # Notifications
    type Notification {
        required property type -> str;  # new_chapter | reply | mention
        required property message -> str;
        property is_read -> bool {
            default := false;
        }
        property link_url -> str;
        property created_at -> datetime {
            default := datetime_current();
        }
        
        required link novel -> Novel;
        required link reader -> Reader;
    }
}
