-- Run as a single migration. Day 4 will introduce client policies and grants.
create table public.profiles (
 id uuid primary key references auth.users(id),
 full_name text not null check (btrim(full_name) <> ''),
 avatar_url text,
 created_at timestamptz not null default now(),
 updated_at timestamptz not null default now()
);
create table public.organizations (
 id uuid primary key default gen_random_uuid(),
 name text not null check (btrim(name) <> ''),
 slug text unique not null check (slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
 created_by uuid not null references public.profiles(id),
 created_at timestamptz not null default now(),
 updated_at timestamptz not null default now()
);
create index organizations_creator on public.organizations(created_by);
create table public.organization_members (
 id uuid primary key default gen_random_uuid(),
 organization_id uuid not null references public.organizations(id),
 user_id uuid not null references public.profiles(id),
 role text not null check (role in ('owner','member','viewer')),
 joined_at timestamptz not null default now(),
 unique (organization_id,user_id)
);
create index memberships_user on public.organization_members(user_id);
create table public.projects (
 id uuid primary key default gen_random_uuid(),
 organization_id uuid not null references public.organizations(id),
 created_by uuid not null references public.profiles(id),
 title text not null check (btrim(title) <> ''),
 description text not null check (btrim(description) <> ''),
 constraints jsonb not null default '[]' check (
   jsonb_typeof(constraints) = 'array' and
   not jsonb_path_exists(constraints, '$[*] ? (@.type() != "string" || @ == "")')),
 execution_id uuid not null unique default gen_random_uuid(),
 status text not null default 'queued' check (status in
 ('queued','planning','running','awaiting_approval','escalated','completed','failed','cancelled')),
 created_at timestamptz not null default now(),
 updated_at timestamptz not null default now(),
 unique (organization_id,id)
);
create index projects_workspace on public.projects(organization_id,created_at,id);
create index projects_creator on public.projects(created_by);
create table public.agents (
 id uuid primary key default gen_random_uuid(),
 organization_id uuid not null references public.organizations(id),
 name text not null check (btrim(name) <> ''),
 role text not null check (btrim(role) <> ''),
 department text not null check (btrim(department) <> ''),
 description text not null check (btrim(description) <> ''),
 capabilities text[] not null default '{}',
 allowed_tools text[] not null default '{}',
 model_config jsonb not null default '{}' check (jsonb_typeof(model_config)='object'),
 status text not null default 'available' check (status in ('available','busy','offline')),
 created_at timestamptz not null default now(),
 updated_at timestamptz not null default now(),
 unique (organization_id,id)
);
create table public.tasks (
 id uuid primary key default gen_random_uuid(),
 organization_id uuid not null,
 project_id uuid not null,
 assigned_agent_id uuid,
 title text not null check (btrim(title) <> ''),
 description text not null check (btrim(description) <> ''),
 status text not null default 'pending' check (status in
 ('pending','blocked','in_progress','in_review','revision_requested','escalated','completed','failed')),
 priority text not null default 'normal' check (priority in ('low','normal','high','urgent')),
 acceptance_criteria text[] not null default '{}',
 revision_count integer not null default 0 check (revision_count >= 0),
 created_at timestamptz not null default now(),
 updated_at timestamptz not null default now(),
 foreign key (organization_id,project_id) references public.projects(organization_id,id),
 foreign key (organization_id,assigned_agent_id) references public.agents(organization_id,id)
);
create index tasks_project_status on public.tasks(project_id,status);
create index tasks_assignee on public.tasks(assigned_agent_id);

create function public.enterprise_touch_updated_at() returns trigger
language plpgsql set search_path = '' as $$
begin
 new.updated_at := clock_timestamp();
 return new;
end;
$$;
alter table public.profiles enable row level security;
revoke all on public.profiles from public, anon, authenticated;
create trigger touch_updated_at before update on public.profiles
for each row execute function public.enterprise_touch_updated_at();
alter table public.organizations enable row level security;
revoke all on public.organizations from public, anon, authenticated;
create trigger touch_updated_at before update on public.organizations
for each row execute function public.enterprise_touch_updated_at();
alter table public.organization_members enable row level security;
revoke all on public.organization_members from public, anon, authenticated;
alter table public.projects enable row level security;
revoke all on public.projects from public, anon, authenticated;
create trigger touch_updated_at before update on public.projects
for each row execute function public.enterprise_touch_updated_at();
alter table public.agents enable row level security;
revoke all on public.agents from public, anon, authenticated;
create trigger touch_updated_at before update on public.agents
for each row execute function public.enterprise_touch_updated_at();
alter table public.tasks enable row level security;
revoke all on public.tasks from public, anon, authenticated;
create trigger touch_updated_at before update on public.tasks
for each row execute function public.enterprise_touch_updated_at();
