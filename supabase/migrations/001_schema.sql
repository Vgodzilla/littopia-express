-- LITTOPIA EXPRESS – schéma privé « lx » (non exposé par l'API publique de Supabase)
create schema if not exists lx;
create extension if not exists pgcrypto with schema extensions;
create table lx.config(k text primary key, v text not null);
create table lx.cards(id text primary key, titre text not null, mission text not null, phrase text not null);
create table lx.measures(id text primary key, cost int not null);
create table lx.qcm_q(q int primary key, titre text not null, question text not null, opts jsonb not null, bonne text not null, explication text not null);
create table lx.sessions(id serial primary key, code text unique not null, state text not null default 'lobby' check (state in ('lobby','running','paused','finished')), started_at bigint, elapsed_ms double precision not null default 0, event_revealed boolean not null default false, created_at timestamptz not null default now());
create table lx.users(id serial primary key, session_id int not null references lx.sessions(id) on delete cascade, prenom text not null, nom text not null, team text check (team in ('bleue','verte')), jpe_group text, token text unique not null, card_id text not null references lx.cards(id), last_seen bigint, created_at timestamptz not null default now(), unique(session_id, card_id));
create table lx.team_picks(session_id int not null references lx.sessions(id) on delete cascade, team text not null check (team in ('bleue','verte')), measure_id text not null references lx.measures(id), picked_at timestamptz not null default clock_timestamp(), primary key(session_id, team, measure_id));
create table lx.fiche(session_id int primary key references lx.sessions(id) on delete cascade, measures jsonb not null default '[]', plan10 text not null default '', plan20 text not null default '', compromis text not null default '', desaccord text not null default '', scores jsonb not null default '{}', validated boolean not null default false, updated_at timestamptz);
create table lx.qcm_a(user_id int not null references lx.users(id) on delete cascade, q int not null references lx.qcm_q(q), choice text not null check (choice in ('A','B','C','D')), correct int not null, primary key(user_id, q));
create table lx.alerts(id serial primary key, session_id int not null references lx.sessions(id) on delete cascade, msg text not null, at timestamptz not null default now());
create table lx.fails(k text not null, at timestamptz not null default now());
create index fails_k_at on lx.fails(k, at);
alter table lx.config enable row level security; alter table lx.cards enable row level security; alter table lx.measures enable row level security; alter table lx.qcm_q enable row level security;
alter table lx.sessions enable row level security; alter table lx.users enable row level security; alter table lx.team_picks enable row level security; alter table lx.fiche enable row level security;
alter table lx.qcm_a enable row level security; alter table lx.alerts enable row level security; alter table lx.fails enable row level security;
revoke all on schema lx from public, anon, authenticated;
