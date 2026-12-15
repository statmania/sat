-- SAT Prep: user progress. Run once in the Supabase SQL Editor (project nxcpwpomuwzgdvlmpzlk).
-- Students sign in with Google; every rule is enforced here, not in the page.
-- Practice-quiz scores are computed in the browser and trusted (the answers are in the page anyway).
-- Mocks should later be graded on the server; see CLAUDE.md.
begin;

create table public.attempts (
  id          uuid primary key default gen_random_uuid(),
  user_id     uuid not null references auth.users(id) on delete cascade,
  quiz_id     text not null check (quiz_id ~ '^[a-z0-9-]{1,80}$'),   -- the set id, e.g. sat-math-mixed-quiz-01
  mode        text not null check (mode in ('quiz', 'mock')),
  score       int  not null check (score >= 0),
  total       int  not null check (total between 1 and 200 and score <= total),
  seconds     int  not null default 0 check (seconds between 0 and 86400),
  created_at  timestamptz not null default now()
);
create index attempts_user_time on public.attempts (user_id, created_at desc);

create table public.attempt_items (
  attempt_id   uuid not null references public.attempts(id) on delete cascade,
  user_id      uuid not null references auth.users(id) on delete cascade,
  question_id  text not null check (question_id ~ '^[a-z]{3}-[0-9]{4}$'),  -- bank id, e.g. alg-0001
  module       int  not null default 1 check (module between 1 and 9),
  answer       text check (length(answer) <= 20),                          -- 'B' or the typed grid-in value; null = skipped
  correct      boolean not null,
  flagged      boolean not null default false,
  primary key (attempt_id, question_id)
);
create index attempt_items_user on public.attempt_items (user_id, question_id);

-- ---------------------------------------------------------------- access
alter table public.attempts      enable row level security;
alter table public.attempt_items enable row level security;

revoke all on public.attempts, public.attempt_items from anon, authenticated;
grant select, delete on public.attempts      to authenticated;   -- delete = "reset my progress"
grant select         on public.attempt_items to authenticated;   -- rows are written only by save_attempt()

create policy "own attempts: read"   on public.attempts      for select to authenticated using (user_id = auth.uid());
create policy "own attempts: delete" on public.attempts      for delete to authenticated using (user_id = auth.uid());
create policy "own items: read"      on public.attempt_items for select to authenticated using (user_id = auth.uid());

-- ---------------------------------------------------------------- the only way to write
-- save_attempt({quiz_id, mode, seconds, items:[{id, module, answer, correct, flagged}, ...]}) -> attempt id
create or replace function public.save_attempt(p jsonb) returns uuid
language plpgsql security definer set search_path = '' as $$
declare
  uid  uuid := auth.uid();
  aid  uuid;
  n    int;
  c    int;
begin
  if uid is null then raise exception 'not signed in' using errcode = '28000'; end if;
  if jsonb_typeof(p->'items') is distinct from 'array' then raise exception 'items must be an array'; end if;
  n := jsonb_array_length(p->'items');
  if n < 1 or n > 200 then raise exception 'bad number of items'; end if;
  if exists (select 1 from jsonb_array_elements(p->'items') i where coalesce(i->>'id', '') !~ '^[a-z]{3}-[0-9]{4}$') then
    raise exception 'bad question id';
  end if;
  -- at most 40 attempts per hour per user
  if (select count(*) from public.attempts where user_id = uid and created_at > now() - interval '1 hour') >= 40 then
    raise exception 'too many attempts, try again later' using errcode = '54000';
  end if;

  select count(*) filter (where coalesce((i->>'correct')::boolean, false)) into c from jsonb_array_elements(p->'items') i;

  insert into public.attempts (user_id, quiz_id, mode, score, total, seconds)
  values (uid, p->>'quiz_id', coalesce(p->>'mode', 'quiz'), c, n,
          least(greatest(coalesce((p->>'seconds')::int, 0), 0), 86400))
  returning id into aid;

  insert into public.attempt_items (attempt_id, user_id, question_id, module, answer, correct, flagged)
  select aid, uid, i->>'id', coalesce((i->>'module')::int, 1), nullif(left(i->>'answer', 20), ''),
         coalesce((i->>'correct')::boolean, false), coalesce((i->>'flagged')::boolean, false)
  from jsonb_array_elements(p->'items') i;

  return aid;
end $$;

revoke all on function public.save_attempt(jsonb) from public, anon;
grant execute on function public.save_attempt(jsonb) to authenticated;

-- ---------------------------------------------------------------- "which quizzes have I attempted"
create view public.my_quiz_progress with (security_invoker = true) as
select quiz_id,
       (array_agg(mode order by created_at desc))[1] as mode,
       count(*)                                      as attempts,
       max(score)                                    as best_score,
       max(total)                                    as total,
       max(created_at)                               as last_attempt
from public.attempts
group by quiz_id;
grant select on public.my_quiz_progress to authenticated;

commit;
