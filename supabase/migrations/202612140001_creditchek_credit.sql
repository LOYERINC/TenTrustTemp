-- CreditChek credit insight: persist only encrypted provider payloads.
alter table public.credit_checks
  add column if not exists subject_type text not null default 'tenant',
  add column if not exists subject_id uuid references auth.users(id),
  add column if not exists result_encrypted text,
  add column if not exists summary jsonb not null default '{}';

alter table public.credit_checks drop constraint if exists credit_checks_status_check;
alter table public.credit_checks add constraint credit_checks_status_check
  check (status in ('not_available','available','no_record'));

create or replace function public.verification_save_credit(
  p_case uuid, p_actor uuid, p_subject text, p_status text,
  p_provider text, p_encrypted text, p_summary jsonb
) returns jsonb language plpgsql security definer set search_path=public as $$
declare saved credit_checks%rowtype; begin
  if p_subject not in ('tenant','guarantor') or p_status not in ('available','no_record') then
    raise exception 'invalid credit result';
  end if;
  perform 1 from verification_cases where id=p_case
    and status in ('consent_given','in_progress','needs_review') and expires_at>now() for update;
  if not found or not exists(select 1 from consents where case_id=p_case
    and subject_id=p_actor and subject_type=p_subject and revoked_at is null and purposes ? 'credit') then
    raise exception 'credit consent required';
  end if;
  insert into credit_checks(case_id,subject_type,subject_id,status,provider,result_encrypted,summary)
    values(p_case,p_subject,p_actor,p_status,p_provider,p_encrypted,coalesce(p_summary,'{}'::jsonb))
    on conflict(case_id) do update set subject_type=excluded.subject_type,subject_id=excluded.subject_id,
      status=excluded.status,provider=excluded.provider,result_encrypted=excluded.result_encrypted,
      summary=excluded.summary,updated_at=now()
    returning * into saved;
  perform verification_audit(p_case,p_actor,p_subject,
    case when p_status='available' then 'credit_report_received' else 'credit_report_no_record' end);
  return jsonb_build_object('id',saved.id,'status',saved.status,'provider',saved.provider);
end $$;

revoke all on function public.verification_save_credit(uuid,uuid,text,text,text,text,jsonb) from public,anon,authenticated;
grant execute on function public.verification_save_credit(uuid,uuid,text,text,text,text,jsonb) to service_role;
