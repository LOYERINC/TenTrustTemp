-- Reserve a credit lookup before the external call. A case gets one attempt so
-- concurrent requests and a repeated no-record result cannot create extra charges.
alter table public.credit_checks drop constraint if exists credit_checks_status_check;
alter table public.credit_checks add constraint credit_checks_status_check
  check (status in ('not_available','checking','available','no_record','failed'));

create function public.verification_begin_credit(p_case uuid,p_actor uuid,p_subject text)
returns boolean language plpgsql security definer set search_path=public as $$
begin
  if p_subject not in ('tenant','guarantor') then return false; end if;
  perform 1 from verification_cases where id=p_case
    and status in ('consent_given','in_progress','needs_review') and expires_at>now() for update;
  if not found or not exists(select 1 from consents where case_id=p_case
    and subject_id=p_actor and subject_type=p_subject and revoked_at is null
    and purposes ? 'credit') then return false; end if;
  update credit_checks set status='checking',subject_type=p_subject,
    subject_id=p_actor,updated_at=now()
    where case_id=p_case and status='not_available';
  if not found then return false; end if;
  perform verification_audit(p_case,p_actor,p_subject,'credit_report_requested');
  return true;
end $$;

create function public.verification_fail_credit(p_case uuid,p_actor uuid,p_subject text)
returns boolean language plpgsql security definer set search_path=public as $$
begin
  update credit_checks set status='failed',updated_at=now()
    where case_id=p_case and subject_id=p_actor and subject_type=p_subject
      and status='checking';
  if not found then return false; end if;
  perform verification_audit(p_case,p_actor,p_subject,'credit_report_failed');
  return true;
end $$;

create or replace function public.verification_save_credit(
  p_case uuid, p_actor uuid, p_subject text, p_status text,
  p_provider text, p_encrypted text, p_summary jsonb
) returns jsonb language plpgsql security definer set search_path=public as $$
declare saved credit_checks%rowtype; begin
  if p_subject not in ('tenant','guarantor') or p_status not in ('available','no_record')
    or nullif(p_provider,'') is null
    or (p_status='available' and nullif(p_encrypted,'') is null)
    or (p_status='no_record' and p_encrypted is not null) then
    raise exception 'invalid credit result';
  end if;
  perform 1 from verification_cases where id=p_case
    and status in ('consent_given','in_progress','needs_review') and expires_at>now() for update;
  if not found or not exists(select 1 from consents where case_id=p_case
    and subject_id=p_actor and subject_type=p_subject and revoked_at is null
    and purposes ? 'credit') then
    raise exception 'credit consent required';
  end if;
  update credit_checks set status=p_status,provider=p_provider,
    result_encrypted=p_encrypted,summary=coalesce(p_summary,'{}'::jsonb),updated_at=now()
    where case_id=p_case and subject_id=p_actor and subject_type=p_subject
      and status='checking'
    returning * into saved;
  if not found then raise exception 'credit request not claimed'; end if;
  perform verification_audit(p_case,p_actor,p_subject,
    case when p_status='available' then 'credit_report_received' else 'credit_report_no_record' end);
  return jsonb_build_object('id',saved.id,'status',saved.status,'provider',saved.provider);
end $$;

revoke all on function public.verification_begin_credit(uuid,uuid,text) from public,anon,authenticated;
grant execute on function public.verification_begin_credit(uuid,uuid,text) to service_role;
revoke all on function public.verification_fail_credit(uuid,uuid,text) from public,anon,authenticated;
grant execute on function public.verification_fail_credit(uuid,uuid,text) to service_role;
revoke all on function public.verification_save_credit(uuid,uuid,text,text,text,text,jsonb) from public,anon,authenticated;
grant execute on function public.verification_save_credit(uuid,uuid,text,text,text,text,jsonb) to service_role;
