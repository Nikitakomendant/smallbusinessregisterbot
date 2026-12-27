create table if not exists settings(id int primary key default 1 check(id=1), data jsonb not null);
create table if not exists services(id serial primary key, title text not null, price numeric not null check(price>=0), minutes int not null check(minutes>0), active bool not null default true);
create table if not exists bookings(id serial primary key, client_id bigint, name text not null, username text,
 title text not null, price numeric not null, starts timestamptz not null, ends timestamptz not null,
 status text not null, reminded bool not null default false,
 exclude using gist (tstzrange(starts,ends) with &&) where (status in ('pending','confirmed','proposed')));
create table if not exists blocks(id serial primary key, starts timestamptz not null, ends timestamptz not null check(ends>starts));
alter table bookings add column if not exists prev_starts timestamptz;
alter table bookings add column if not exists prev_status text;
alter table bookings add column if not exists remind bool not null default true;
create table if not exists owner(id int primary key default 1 check(id=1), tg bigint not null);
