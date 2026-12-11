-- ChashiBondhu migration 013 - Guest checkout (UI-4)
-- Run AFTER 012: Supabase Dashboard -> SQL Editor -> New query -> paste this whole file -> Run.
-- Safe to run again. One transaction.
--
-- * orders.customer_id may be NULL: a guest order (no account). It must then carry guest_name, a hash of its
--   secret tracking link (guest_token_hash) and a copy of the cart lines (guest_lines).
-- * new order status 'pending_confirmation': a guest order waits until an ADMIN phones the buyer and confirms it.
--   Until then it has NO order_items rows, so no farmer page can show it (farmer pages read order_items only).
--   Only guest orders can be in this status. Nothing in the code or the database confirms an order by itself.
-- * verified_at / verified_by / verify_note: when, by which admin, and with what note the phone check was done.
-- * the two customer-notification triggers skip guest orders (notifications.user_id is NOT NULL).
-- * indexes for the duplicate check (same phone, recent orders) and for the tracking link.

BEGIN;

-- 1) guest order columns --------------------------------------------------------------------------------------
ALTER TABLE orders ALTER COLUMN customer_id DROP NOT NULL;
ALTER TABLE orders ADD COLUMN IF NOT EXISTS guest_name       text;
ALTER TABLE orders ADD COLUMN IF NOT EXISTS guest_token_hash text;
ALTER TABLE orders ADD COLUMN IF NOT EXISTS guest_lines      jsonb;
ALTER TABLE orders ADD COLUMN IF NOT EXISTS verified_at      timestamptz;
ALTER TABLE orders ADD COLUMN IF NOT EXISTS verified_by      bigint REFERENCES users(id) ON DELETE SET NULL;
ALTER TABLE orders ADD COLUMN IF NOT EXISTS verify_note      text;

-- 2) status: + 'pending_confirmation' (guest orders only) ------------------------------------------------------
ALTER TABLE orders DROP CONSTRAINT IF EXISTS orders_status_check;
ALTER TABLE orders ADD  CONSTRAINT orders_status_check
  CHECK (status IN ('pending_confirmation', 'pending', 'confirmed', 'shipped', 'delivered', 'cancelled'));

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'orders_guest_shape') THEN
    ALTER TABLE orders ADD CONSTRAINT orders_guest_shape CHECK (
      customer_id IS NOT NULL
      OR (guest_name IS NOT NULL AND length(guest_name) BETWEEN 2 AND 100
          AND guest_token_hash IS NOT NULL AND length(guest_token_hash) = 64
          AND jsonb_typeof(guest_lines) = 'array'));
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'orders_confirmation_guest_only') THEN
    ALTER TABLE orders ADD CONSTRAINT orders_confirmation_guest_only
      CHECK (status <> 'pending_confirmation' OR customer_id IS NULL);
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'orders_verify_note_len') THEN
    ALTER TABLE orders ADD CONSTRAINT orders_verify_note_len CHECK (verify_note IS NULL OR length(verify_note) <= 500);
  END IF;
END $$;

CREATE UNIQUE INDEX IF NOT EXISTS uq_orders_guest_token ON orders (guest_token_hash) WHERE guest_token_hash IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_orders_guest_phone ON orders (phone, created_at DESC) WHERE customer_id IS NULL;
CREATE INDEX IF NOT EXISTS ix_orders_awaiting ON orders (created_at) WHERE status = 'pending_confirmation';

-- 3) customer notifications: guest orders have no account to notify --------------------------------------------
CREATE OR REPLACE FUNCTION notify_item_status() RETURNS trigger AS $$
DECLARE o RECORD; bn TEXT; en TEXT;
BEGIN
  IF NEW.farmer_status = OLD.farmer_status THEN RETURN NEW; END IF;
  SELECT id, order_number, customer_id INTO o FROM orders WHERE id = NEW.order_id;
  IF o.customer_id IS NULL THEN RETURN NEW; END IF;                 -- guest order: they follow the tracking link
  bn := CASE NEW.farmer_status WHEN 'accepted' THEN 'কৃষক অর্ডার নিশ্চিত করেছেন'
                               WHEN 'packed' THEN 'পণ্য ডেলিভারির জন্য প্রস্তুত'
                               WHEN 'handed_over' THEN 'পণ্য পাঠানো হয়েছে'
                               WHEN 'rejected' THEN 'কৃষক এই পণ্যটি দিতে পারছেন না' ELSE NULL END;
  en := CASE NEW.farmer_status WHEN 'accepted' THEN 'The farmer confirmed your order'
                               WHEN 'packed' THEN 'Ready for delivery'
                               WHEN 'handed_over' THEN 'Out for delivery'
                               WHEN 'rejected' THEN 'The farmer cannot supply this item' ELSE NULL END;
  IF bn IS NOT NULL THEN
    INSERT INTO notifications (user_id, kind, title, body, link, dedupe_key)
    VALUES (o.customer_id, 'order', bn || ' / ' || en, NEW.title || ' · ' || o.order_number,
            '/customer/orders/' || o.order_number, 'item:' || NEW.id || ':' || NEW.farmer_status)
    ON CONFLICT (user_id, dedupe_key) WHERE dedupe_key IS NOT NULL DO NOTHING;
  END IF;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION notify_order_status() RETURNS trigger AS $$
DECLARE bn TEXT; en TEXT;
BEGIN
  IF NEW.status = OLD.status THEN RETURN NEW; END IF;
  IF NEW.customer_id IS NULL THEN RETURN NEW; END IF;               -- guest order: they follow the tracking link
  bn := CASE NEW.status WHEN 'delivered' THEN 'অর্ডার ডেলিভারি হয়েছে' WHEN 'cancelled' THEN 'অর্ডার বাতিল হয়েছে'
                        WHEN 'shipped' THEN 'অর্ডার পাঠানো হয়েছে' WHEN 'confirmed' THEN 'অর্ডার নিশ্চিত হয়েছে' ELSE NULL END;
  en := CASE NEW.status WHEN 'delivered' THEN 'Order delivered' WHEN 'cancelled' THEN 'Order cancelled'
                        WHEN 'shipped' THEN 'Order shipped' WHEN 'confirmed' THEN 'Order confirmed' ELSE NULL END;
  IF bn IS NOT NULL THEN
    INSERT INTO notifications (user_id, kind, title, body, link, dedupe_key)
    VALUES (NEW.customer_id, 'order', bn || ' / ' || en, NEW.order_number, '/customer/orders/' || NEW.order_number,
            'order:' || NEW.id || ':' || NEW.status)
    ON CONFLICT (user_id, dedupe_key) WHERE dedupe_key IS NOT NULL DO NOTHING;
  END IF;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- 4) record the migration -------------------------------------------------------------------------------------
DO $$ BEGIN
  IF (SELECT data_type FROM information_schema.columns WHERE table_schema = 'public'
      AND table_name = 'schema_migrations' AND column_name = 'version') IN ('integer', 'bigint', 'smallint') THEN
    EXECUTE 'INSERT INTO schema_migrations (version) SELECT 13 WHERE NOT EXISTS (SELECT 1 FROM schema_migrations WHERE version = 13)';
  ELSE
    EXECUTE 'INSERT INTO schema_migrations (version) SELECT ''013_guest_checkout'' WHERE NOT EXISTS (SELECT 1 FROM schema_migrations WHERE version::text = ''013_guest_checkout'')';
  END IF;
END $$;

COMMIT;

/* ROLLBACK (by hand only). Guest orders cannot stay: first decide what to do with them, for example
BEGIN;
DELETE FROM orders WHERE customer_id IS NULL;            -- removes guest orders and (cascade) their items
ALTER TABLE orders DROP CONSTRAINT IF EXISTS orders_guest_shape;
ALTER TABLE orders DROP CONSTRAINT IF EXISTS orders_confirmation_guest_only;
ALTER TABLE orders DROP CONSTRAINT IF EXISTS orders_verify_note_len;
ALTER TABLE orders DROP CONSTRAINT IF EXISTS orders_status_check;
ALTER TABLE orders ADD  CONSTRAINT orders_status_check CHECK (status IN ('pending', 'confirmed', 'shipped', 'delivered', 'cancelled'));
ALTER TABLE orders ALTER COLUMN customer_id SET NOT NULL;
DROP INDEX IF EXISTS uq_orders_guest_token, ix_orders_guest_phone, ix_orders_awaiting;
ALTER TABLE orders DROP COLUMN guest_name, DROP COLUMN guest_token_hash, DROP COLUMN guest_lines,
                   DROP COLUMN verified_at, DROP COLUMN verified_by, DROP COLUMN verify_note;
-- then run the two notify_* functions from 004_marketplace.sql again
DELETE FROM schema_migrations WHERE version::text IN ('13', '013_guest_checkout');
COMMIT;
*/
