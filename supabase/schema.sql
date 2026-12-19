-- KAAM SANGAM schema v1.1. Run in Supabase SQL Editor on a fresh project.
-- Public directory intentionally excludes phone/WhatsApp numbers until explicit contact-consent controls are implemented.
create extension if not exists pgcrypto;
create table if not exists public.profiles(id uuid primary key references auth.users(id) on delete cascade,role text not null check(role in('customer','provider','admin')),role_selected boolean not null default true,full_name text not null default '',city text not null default 'Meerut',locality text,created_at timestamptz not null default now());
create table if not exists public.provider_profiles(id uuid primary key references public.profiles(id) on delete cascade,display_name text not null default '',business_name text,bio text,city text not null default 'Meerut',locality text,years_experience integer check(years_experience is null or years_experience>=0),is_active boolean not null default true,is_verified boolean not null default false,verified_at timestamptz,average_rating numeric(2,1) not null default 0,review_count integer not null default 0,created_at timestamptz not null default now());
create table if not exists public.provider_services(id uuid primary key default gen_random_uuid(),provider_id uuid not null references public.provider_profiles(id) on delete cascade,service_name text not null,category_name text not null,created_at timestamptz not null default now());
create table if not exists public.reviews(id uuid primary key default gen_random_uuid(),provider_id uuid not null references public.provider_profiles(id) on delete cascade,customer_id uuid not null references public.profiles(id) on delete cascade,rating integer not null check(rating between 1 and 5),review_text text,moderation_status text not null default 'pending' check(moderation_status in('pending','published','rejected')),created_at timestamptz not null default now(),unique(provider_id,customer_id));
create table if not exists public.reports(id uuid primary key default gen_random_uuid(),reporter_id uuid not null references public.profiles(id) on delete cascade,provider_id uuid not null references public.provider_profiles(id) on delete cascade,reason text not null,details text,status text not null default 'open' check(status in('open','reviewing','resolved','dismissed')),created_at timestamptz not null default now());
create table if not exists public.saved_providers(customer_id uuid not null references public.profiles(id) on delete cascade,provider_id uuid not null references public.provider_profiles(id) on delete cascade,created_at timestamptz not null default now(),primary key(customer_id,provider_id));
create or replace function public.prevent_profile_role_change() returns trigger language plpgsql set search_path=public as $$
begin
 if old.role_selected and (new.role is distinct from old.role or new.role_selected is distinct from old.role_selected) then
  raise exception 'Account type is locked after initial selection';
 end if;
 if not old.role_selected and new.role_selected and new.role not in('customer','provider') then
  raise exception 'Invalid initial account type';
 end if;
 if not old.role_selected and not new.role_selected and new.role is distinct from old.role then
  raise exception 'Invalid account type change';
 end if;
 return new;
end;
$$;
drop trigger if exists protect_profile_role on public.profiles;
create trigger protect_profile_role before update on public.profiles for each row execute function public.prevent_profile_role_change();
create or replace function public.ensure_my_profile(requested_role text) returns text language plpgsql security definer set search_path=public,auth as $$ declare uid uuid:=auth.uid(); begin if uid is null then raise exception 'Authentication required'; end if; if requested_role not in('customer','provider') then raise exception 'Invalid account type'; end if; if exists(select 1 from public.profiles where id=uid) then
  if not (select role_selected from public.profiles where id=uid) then
   update public.profiles set role=requested_role,role_selected=true where id=uid;
   if requested_role='provider' then insert into public.provider_profiles(id,display_name) values(uid,coalesce((select raw_user_meta_data->>'full_name' from auth.users where id=uid),'')) on conflict(id) do nothing; end if;
   return requested_role;
  end if;
  return(select role from public.profiles where id=uid);
 end if; insert into public.profiles(id,role,full_name) values(uid,requested_role,coalesce((select raw_user_meta_data->>'full_name' from auth.users where id=uid),'')); if requested_role='provider' then insert into public.provider_profiles(id,display_name) values(uid,coalesce((select raw_user_meta_data->>'full_name' from auth.users where id=uid),'')); end if; return requested_role; end; $$;
revoke all on function public.ensure_my_profile(text) from public; grant execute on function public.ensure_my_profile(text) to authenticated;
create or replace function public.handle_new_user() returns trigger language plpgsql security definer set search_path=public as $$ declare chosen_role text; begin chosen_role:=coalesce(new.raw_user_meta_data->>'role','customer'); if chosen_role not in('customer','provider') then chosen_role:='customer'; end if; insert into public.profiles(id,role,role_selected,full_name,city,locality) values(new.id,chosen_role,(new.raw_user_meta_data ? 'role'),coalesce(new.raw_user_meta_data->>'full_name',''),coalesce(new.raw_user_meta_data->>'city','Meerut'),nullif(new.raw_user_meta_data->>'locality','')); if chosen_role='provider' then insert into public.provider_profiles(id,display_name,city,locality) values(new.id,coalesce(new.raw_user_meta_data->>'full_name',''),coalesce(new.raw_user_meta_data->>'city','Meerut'),nullif(new.raw_user_meta_data->>'locality','')); end if; return new; end; $$;
drop trigger if exists on_auth_user_created on auth.users; create trigger on_auth_user_created after insert on auth.users for each row execute function public.handle_new_user();
alter table public.profiles enable row level security; alter table public.provider_profiles enable row level security; alter table public.provider_services enable row level security; alter table public.reviews enable row level security; alter table public.reports enable row level security; alter table public.saved_providers enable row level security;
drop policy if exists "profiles read own" on public.profiles; create policy "profiles read own" on public.profiles for select to authenticated using(auth.uid()=id);
drop policy if exists "profiles update own" on public.profiles; create policy "profiles update own" on public.profiles for update to authenticated using(auth.uid()=id) with check(auth.uid()=id);
drop policy if exists "public read active providers" on public.provider_profiles; create policy "public read active providers" on public.provider_profiles for select to anon,authenticated using(is_active=true);
drop policy if exists "provider insert own profile" on public.provider_profiles; create policy "provider insert own profile" on public.provider_profiles for insert to authenticated with check(auth.uid()=id and exists(select 1 from public.profiles p where p.id=auth.uid() and p.role='provider'));
drop policy if exists "provider update own profile" on public.provider_profiles; create policy "provider update own profile" on public.provider_profiles for update to authenticated using(auth.uid()=id and exists(select 1 from public.profiles p where p.id=auth.uid() and p.role='provider')) with check(auth.uid()=id);
drop policy if exists "public read services" on public.provider_services; create policy "public read services" on public.provider_services for select to anon,authenticated using(exists(select 1 from public.provider_profiles p where p.id=provider_id and p.is_active=true));
drop policy if exists "provider manage own services" on public.provider_services; create policy "provider manage own services" on public.provider_services for all to authenticated using(auth.uid()=provider_id and exists(select 1 from public.profiles p where p.id=auth.uid() and p.role='provider')) with check(auth.uid()=provider_id and exists(select 1 from public.profiles p where p.id=auth.uid() and p.role='provider'));
drop policy if exists "public read published reviews" on public.reviews; create policy "public read published reviews" on public.reviews for select to anon,authenticated using(moderation_status='published');
drop policy if exists "customer submit own review" on public.reviews; create policy "customer submit own review" on public.reviews for insert to authenticated with check(auth.uid()=customer_id and exists(select 1 from public.profiles p where p.id=auth.uid() and p.role='customer'));
drop policy if exists "customer read own reports" on public.reports; create policy "customer read own reports" on public.reports for select to authenticated using(auth.uid()=reporter_id);
drop policy if exists "customer create report" on public.reports; create policy "customer create report" on public.reports for insert to authenticated with check(auth.uid()=reporter_id and exists(select 1 from public.profiles p where p.id=auth.uid() and p.role='customer'));
drop policy if exists "customer manage saved providers" on public.saved_providers; create policy "customer manage saved providers" on public.saved_providers for all to authenticated using(auth.uid()=customer_id and exists(select 1 from public.profiles p where p.id=auth.uid() and p.role='customer')) with check(auth.uid()=customer_id and exists(select 1 from public.profiles p where p.id=auth.uid() and p.role='customer'));
create index if not exists provider_city_locality_idx on public.provider_profiles(city,locality); create index if not exists provider_active_verified_idx on public.provider_profiles(is_active,is_verified); create index if not exists provider_services_search_idx on public.provider_services using gin(to_tsvector('simple',service_name||' '||category_name));
