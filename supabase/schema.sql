-- UPSC Tracker: database setup. Paste all of this into Supabase → SQL Editor → Run.
-- Safe to run more than once.

-- 1. One row per account holding the whole tracker (logs, tests, answers, time entries).
create table if not exists public.tracker_state (
  user_id    uuid primary key references auth.users(id) on delete cascade,
  data       jsonb not null,
  rev        bigint not null default 1,   -- bumps on every save; stops two devices overwriting each other
  updated_at timestamptz not null default now()
);

alter table public.tracker_state enable row level security;

revoke all on public.tracker_state from anon;
grant select, insert, update on public.tracker_state to authenticated;

drop policy if exists "tracker: read own"   on public.tracker_state;
drop policy if exists "tracker: insert own" on public.tracker_state;
drop policy if exists "tracker: update own" on public.tracker_state;

create policy "tracker: read own" on public.tracker_state
  for select to authenticated using ((select auth.uid()) = user_id);
create policy "tracker: insert own" on public.tracker_state
  for insert to authenticated with check ((select auth.uid()) = user_id);
create policy "tracker: update own" on public.tracker_state
  for update to authenticated using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);

-- 2. Diagrams: a private bucket. Each account can only see and change files in its own folder.
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('diagrams', 'diagrams', false, 1048576, array['image/jpeg'])
on conflict (id) do update set public = false, file_size_limit = 1048576, allowed_mime_types = array['image/jpeg'];

drop policy if exists "diagrams: read own"   on storage.objects;
drop policy if exists "diagrams: add own"    on storage.objects;
drop policy if exists "diagrams: change own" on storage.objects;
drop policy if exists "diagrams: delete own" on storage.objects;

create policy "diagrams: read own" on storage.objects
  for select to authenticated
  using (bucket_id = 'diagrams' and (storage.foldername(name))[1] = (select auth.uid())::text);
create policy "diagrams: add own" on storage.objects
  for insert to authenticated
  with check (bucket_id = 'diagrams' and (storage.foldername(name))[1] = (select auth.uid())::text);
create policy "diagrams: change own" on storage.objects
  for update to authenticated
  using (bucket_id = 'diagrams' and (storage.foldername(name))[1] = (select auth.uid())::text)
  with check (bucket_id = 'diagrams' and (storage.foldername(name))[1] = (select auth.uid())::text);
create policy "diagrams: delete own" on storage.objects
  for delete to authenticated
  using (bucket_id = 'diagrams' and (storage.foldername(name))[1] = (select auth.uid())::text);

-- 3. SFG test papers: one row per uploaded test (question text, options, solutions).
--    Scores, reasons and notes live in tracker_state; this keeps that row small.
create table if not exists public.sfg_papers (
  user_id    uuid not null references auth.users(id) on delete cascade,
  id         text not null,
  data       jsonb not null,
  created_at timestamptz not null default now(),
  primary key (user_id, id)
);

alter table public.sfg_papers enable row level security;

revoke all on public.sfg_papers from anon;
grant select, insert, update, delete on public.sfg_papers to authenticated;

drop policy if exists "sfg: read own"   on public.sfg_papers;
drop policy if exists "sfg: insert own" on public.sfg_papers;
drop policy if exists "sfg: update own" on public.sfg_papers;
drop policy if exists "sfg: delete own" on public.sfg_papers;

create policy "sfg: read own" on public.sfg_papers
  for select to authenticated using ((select auth.uid()) = user_id);
create policy "sfg: insert own" on public.sfg_papers
  for insert to authenticated with check ((select auth.uid()) = user_id);
create policy "sfg: update own" on public.sfg_papers
  for update to authenticated using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);
create policy "sfg: delete own" on public.sfg_papers
  for delete to authenticated using ((select auth.uid()) = user_id);

-- 4. Notes PDFs: a private bucket, up to 50 MB per PDF (the free plan's file limit).
--    Each account can only see and change files in its own folder.
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('books', 'books', false, 52428800, array['application/pdf'])
on conflict (id) do update set public = false, file_size_limit = 52428800, allowed_mime_types = array['application/pdf'];

drop policy if exists "books: read own"   on storage.objects;
drop policy if exists "books: add own"    on storage.objects;
drop policy if exists "books: change own" on storage.objects;
drop policy if exists "books: delete own" on storage.objects;

create policy "books: read own" on storage.objects
  for select to authenticated
  using (bucket_id = 'books' and (storage.foldername(name))[1] = (select auth.uid())::text);
create policy "books: add own" on storage.objects
  for insert to authenticated
  with check (bucket_id = 'books' and (storage.foldername(name))[1] = (select auth.uid())::text);
create policy "books: change own" on storage.objects
  for update to authenticated
  using (bucket_id = 'books' and (storage.foldername(name))[1] = (select auth.uid())::text)
  with check (bucket_id = 'books' and (storage.foldername(name))[1] = (select auth.uid())::text);
create policy "books: delete own" on storage.objects
  for delete to authenticated
  using (bucket_id = 'books' and (storage.foldername(name))[1] = (select auth.uid())::text);
