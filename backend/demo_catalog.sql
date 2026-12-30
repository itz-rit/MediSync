-- Run once in a new, empty Supabase portfolio project only.
begin;
create table public.demo_fees (
  department smallint primary key check (department between 0 and 9),
  paise integer not null check (paise between 10000 and 500000)
);
alter table public.demo_fees enable row level security;
revoke all on public.demo_fees from public, anon, authenticated;
grant select on public.demo_fees to anon;
create policy read_synthetic_fees on public.demo_fees for select to anon using (true);
-- Cardiology, Neurology, Orthopaedics, Paediatrics, Dermatology,
-- Oncology, Ophthalmology, General, ENT, Gynaecology
insert into public.demo_fees values
(0,85000),(1,90000),(2,75000),(3,50000),(4,55000),
(5,95000),(6,65000),(7,40000),(8,55000),(9,70000);
commit;
