-- Tiny public table that an external cron job reads every few days so the free-tier project is not paused for inactivity.
begin;
create table public.keepalive (id int primary key, note text);
insert into public.keepalive values (1, 'ping');
alter table public.keepalive enable row level security;
create policy "anyone can read keepalive" on public.keepalive for select to anon, authenticated using (true);
grant select on public.keepalive to anon, authenticated;
commit;
