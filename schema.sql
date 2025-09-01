CREATE DATABASE IF NOT EXISTS recipes_app CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE recipes_app;

CREATE TABLE IF NOT EXISTS users (
  id              BIGINT PRIMARY KEY AUTO_INCREMENT,
  email           VARCHAR(190) UNIQUE NOT NULL,
  password_hash   VARCHAR(255) NULL,
  role            ENUM('free','premium') NOT NULL DEFAULT 'free',
  trial_ends_at   DATETIME NULL,
  suggestions_made INT NOT NULL DEFAULT 0,
  created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS recipes (
  id           BIGINT PRIMARY KEY AUTO_INCREMENT,
  title        VARCHAR(255) NOT NULL,
  ingredients  TEXT NOT NULL,
  instructions TEXT NOT NULL,
  source       ENUM('ai','manual') NOT NULL DEFAULT 'ai',
  created_by   BIGINT NULL,
  created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX (title)
) ENGINE=InnoDB;

-- when we save a suggestion we keep a link between user and the recipes returned
CREATE TABLE IF NOT EXISTS user_recipes (
  user_id   BIGINT NOT NULL,
  recipe_id BIGINT NOT NULL,
  saved_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (user_id, recipe_id),
  CONSTRAINT fk_ur_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  CONSTRAINT fk_ur_recipe FOREIGN KEY (recipe_id) REFERENCES recipes(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- payment tracking for audits and support
CREATE TABLE IF NOT EXISTS payments (
  id            BIGINT PRIMARY KEY AUTO_INCREMENT,
  user_id       BIGINT NOT NULL,
  provider      VARCHAR(32) NOT NULL,
  api_ref       VARCHAR(191) NOT NULL,         -- your reference
  invoice_id    VARCHAR(191) NULL,             -- IntaSend invoice_id when available
  status        ENUM('pending','complete','failed') NOT NULL DEFAULT 'pending',
  amount        DECIMAL(12,2) NOT NULL,
  currency      VARCHAR(8) NOT NULL,
  checkout_url  TEXT NULL,
  payload_json  JSON NULL,
  created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT fk_p_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  INDEX (api_ref),
  INDEX (status)
) ENGINE=InnoDB;
