-- Espaces organisateur et expert, routage, limitation d'essais, PIN (stockés hachés, jamais en clair)
create function lx.role_of(p_path text, h jsonb) returns text language sql stable as $$
 select case when p_path like '/api/expert/%' and lx.hash(coalesce(h->>'x-expert-pin',''))=(select v from lx.config where k='expert_pin_hash') then 'expert'
  when p_path like '/api/admin/%' and lx.hash(coalesce(h->>'x-admin-pin',''))=(select v from lx.config where k='admin_pin_hash') then 'admin' end $$;
create function lx.admin_s(p_path text, p_method text, p_role text, b jsonb) returns jsonb language plpgsql as $$
declare m text[]; s lx.sessions; u lx.users; v_act text; v_code text; v_now bigint:=lx.now_ms(); v_tm text; al text:='ABCDEFGHJKMNPQRSTUVWXYZ23456789'; i int; nb bigint; ids int[];
begin
 if p_method='GET' and p_path='/api/admin/ping' then return lx.resp(200,jsonb_build_object('role',p_role)); end if;
 if p_method='POST' and p_path='/api/admin/sessions' then
  if p_role<>'admin' then return lx.resp(403,'{"error":"reserve_organisateur"}'); end if;
  loop v_code:=''; for i in 1..6 loop v_code:=v_code||substr(al,1+(get_byte(extensions.gen_random_bytes(1),0)%length(al)),1); end loop; exit when not exists(select 1 from lx.sessions where code=v_code); end loop;
  insert into lx.sessions(code) values(v_code); return lx.resp(201,jsonb_build_object('code',v_code));
 end if;
 m:=regexp_match(p_path,'^/api/admin/users/(\d+)/(team|reissue|group)$');
 if m is not null then
  if p_role<>'admin' then return lx.resp(403,'{"error":"reserve_organisateur"}'); end if;
  select * into u from lx.users where id=m[1]::int; if not found then return lx.resp(404,'{"error":"utilisateur_introuvable"}'); end if;
  if m[2]='group' then update lx.users set jpe_group=nullif(left(btrim(coalesce(b->>'group','')),60),'') where id=u.id; return lx.resp(200,'{"ok":true}'); end if;
  if m[2]='reissue' then update lx.users set token=encode(extensions.gen_random_bytes(24),'hex') where id=u.id returning token into v_code; return lx.resp(200,jsonb_build_object('token',v_code)); end if;
  select * into s from lx.sessions where id=u.session_id for update; if s.state<>'lobby' then return lx.resp(409,'{"error":"partie_commencee"}'); end if;
  if jsonb_exists(b,'team') and jsonb_typeof(b->'team') not in ('string','null') then return lx.resp(400,'{"error":"equipe"}'); end if;
  v_tm:=case when jsonb_typeof(b->'team')='string' then b->>'team' else null end;
  if v_tm is not null and v_tm not in ('bleue','verte') then return lx.resp(400,'{"error":"equipe"}'); end if;
  if v_tm is not null and (select count(*) from lx.users where session_id=s.id and team=v_tm and id<>u.id)>=4 then return lx.resp(409,'{"error":"equipe_complete"}'); end if;
  update lx.users set team=v_tm where id=u.id; return lx.resp(200,'{"ok":true}');
 end if;
 m:=regexp_match(p_path,'^/api/admin/sessions/([A-Z0-9]+)(?:/(start|pause|resume|reveal-event|next|finish|validate-fiche|reset|fiche|results))?$');
 if m is null then return lx.resp(404,'{"error":"introuvable"}'); end if;
 select * into s from lx.sessions where code=m[1] for update; if not found then return lx.resp(404,'{"error":"session_introuvable"}'); end if; v_act:=m[2];
 if v_act='fiche' then return lx.resp(200,jsonb_build_object('fiche',lx.fiche_of(s.id),'picks',lx.picks_of(s.id))); end if;
 if v_act='results' then
  return lx.resp(200,jsonb_build_object('fiche',lx.fiche_of(s.id),'picks',lx.picks_of(s.id),'clock',lx.clock(s),
   'qcm',coalesce((select jsonb_agg(jsonb_build_object('prenom',x.prenom,'nom',x.nom,'score',coalesce((select sum(correct) from lx.qcm_a where user_id=x.id),0),'answered',(select count(*) from lx.qcm_a where user_id=x.id)) order by x.id) from lx.users x where x.session_id=s.id),'[]'::jsonb)));
 end if;
 if v_act is null then
  return lx.resp(200,jsonb_build_object('participants',coalesce((select jsonb_agg(jsonb_build_object('id',x.id,'prenom',x.prenom,'nom',x.nom,'team',x.team,'group',x.jpe_group,'card',x.card_id,'seenMs',case when x.last_seen is null then null else v_now-x.last_seen end) order by x.id) from lx.users x where x.session_id=s.id),'[]'::jsonb),
   'fiche',jsonb_build_object('validated',(lx.fiche_of(s.id)->>'validated')::boolean,'measures',jsonb_array_length(lx.fiche_of(s.id)->'measures')),
   'cardsLeft',(select count(*) from lx.cards)-(select count(*) from lx.users where session_id=s.id),
   'alerts',coalesce((select jsonb_agg(jsonb_build_object('msg',a.msg,'at',floor(extract(epoch from a.at)*1000))) from lx.alerts a where a.session_id=s.id),'[]'::jsonb),'clock',lx.clock(s)));
 end if;
 if p_method<>'POST' then return lx.resp(405,'{"error":"methode"}'); end if;
 if v_act='start' and s.state='lobby' then update lx.sessions set state='running',started_at=v_now where id=s.id;
 elsif v_act='pause' and s.state='running' then update lx.sessions set state='paused',elapsed_ms=elapsed_ms+(v_now-started_at),started_at=null where id=s.id;
 elsif v_act='resume' and s.state='paused' then update lx.sessions set state='running',started_at=v_now where id=s.id;
 elsif v_act='reveal-event' then if s.event_revealed then return lx.resp(409,'{"error":"evenement_deja_revele"}'); end if; update lx.sessions set event_revealed=true where id=s.id;
 elsif v_act='next' and s.state in ('running','paused') then
  select b2 into nb from unnest(array[0,120000,240000,480000,840000,1020000,1200000]::bigint[]) b2 where b2>(lx.clock(s)->>'elapsedMs')::bigint+500 order by b2 limit 1;
  if nb is null then return lx.resp(409,'{"error":"derniere_etape"}'); end if;
  update lx.sessions set elapsed_ms=nb,started_at=case when s.state='running' then v_now else null end where id=s.id;
 elsif v_act='finish' and s.state in ('running','paused') then update lx.sessions set state='finished',elapsed_ms=elapsed_ms+case when s.state='running' then v_now-started_at else 0 end,started_at=null where id=s.id;
 elsif v_act='validate-fiche' then
  if jsonb_array_length(lx.fiche_of(s.id)->'measures')<>3 then return lx.resp(409,'{"error":"trois_mesures_requises"}'); end if;
  insert into lx.fiche(session_id,validated) values(s.id,true) on conflict(session_id) do update set validated=true;
 elsif v_act='reset' then
  if p_role<>'admin' then return lx.resp(403,'{"error":"reserve_organisateur"}'); end if;
  if b->>'confirm' is distinct from s.code then return lx.resp(409,'{"error":"confirmation_requise"}'); end if;
  delete from lx.users where session_id=s.id; delete from lx.team_picks where session_id=s.id; delete from lx.fiche where session_id=s.id; delete from lx.alerts where session_id=s.id;
  update lx.sessions set state='lobby',started_at=null,elapsed_ms=0,event_revealed=false where id=s.id;
 else return lx.resp(409,'{"error":"action_impossible_dans_cet_etat"}'); end if;
 select * into s from lx.sessions where id=s.id; return lx.resp(200,jsonb_build_object('clock',lx.clock(s)));
end $$;
create function lx.route(p_method text, p_path text, b jsonb, h jsonb) returns jsonb language plpgsql as $$
declare v_role text; t text:=regexp_replace(coalesce(h->>'authorization',''),'^Bearer ','');
begin
 if p_path like '/api/admin/%' or p_path like '/api/expert/%' then
  v_role:=lx.role_of(p_path,h); if v_role is null then return lx.resp(401,'{"error":"pin_invalide"}'); end if;
  return lx.admin_s(replace(p_path,'/api/expert/','/api/admin/'),p_method,v_role,b);
 end if;
 if p_method='POST' and p_path='/api/join' then return lx.join_s(b);
 elsif p_method='GET' and p_path='/api/me' then return lx.me_s(t);
 elsif p_method='POST' and p_path='/api/team/select' then return lx.select_s(t,b);
 elsif p_path='/api/fiche' and p_method='GET' then return lx.fiche_get(t);
 elsif p_path='/api/fiche' and p_method='PUT' then return lx.fiche_put(t,b);
 elsif p_path='/api/qcm' and p_method='GET' then return lx.qcm_s(t,'{}'::jsonb,false);
 elsif p_path='/api/qcm/answer' and p_method='POST' then return lx.qcm_s(t,b,true);
 end if;
 return lx.resp(404,'{"error":"introuvable"}');
end $$;
create function lx.dispatch(p_method text, p_path text, p_body jsonb, p_headers jsonb) returns jsonb language plpgsql as $$
declare v_ip text:=coalesce(p_headers->>'x-lx-ip','?'); v_grp int:=case when p_path ~ '^/api/(admin|expert)/' then 1 when p_path='/api/join' then 2 else 0 end; v_k text; n int; res jsonb;
begin
 v_k:=v_ip||'|'||v_grp;
 if v_grp>0 then select count(*) into n from lx.fails f where f.k=v_k and f.at>now()-interval '5 minutes'; if n>=case v_grp when 1 then 10 else 60 end then return lx.resp(429,'{"error":"trop_de_tentatives"}'); end if; end if;
 begin res:=lx.route(p_method,p_path,coalesce(p_body,'{}'::jsonb),coalesce(p_headers,'{}'::jsonb));
 exception when others then raise warning 'lx.route % %',sqlstate,sqlerrm; res:=lx.resp(500,'{"error":"serveur"}'); end;
 if v_grp>0 and (res->>'status')::int in (401,404) then insert into lx.fails(k) values(v_k); delete from lx.fails where at<now()-interval '1 day'; end if;
 return res;
end $$;
create function public.lx_api(p_method text, p_path text, p_body jsonb default '{}', p_headers jsonb default '{}') returns jsonb language sql security definer set search_path=lx,extensions,public as $$ select lx.dispatch(p_method,p_path,p_body,p_headers) $$;
create function lx.init_pins() returns jsonb language plpgsql as $$
declare a text:=''; e text:=''; al text:='abcdefghjkmnpqrstuvwxyzABCDEFGHJKMNPQRSTUVWXYZ23456789'; i int;
begin
 insert into lx.config(k,v) values('salt',encode(extensions.gen_random_bytes(16),'hex')) on conflict(k) do nothing;
 for i in 1..14 loop a:=a||substr(al,1+(get_byte(extensions.gen_random_bytes(1),0)%length(al)),1); e:=e||substr(al,1+(get_byte(extensions.gen_random_bytes(1),0)%length(al)),1); end loop;
 insert into lx.config(k,v) values('admin_pin_hash',lx.hash(a)),('expert_pin_hash',lx.hash(e)) on conflict(k) do update set v=excluded.v;
 return jsonb_build_object('organisateur',a,'expert',e);
end $$;
create function lx.set_pin(p_role text, p_pin text) returns void language plpgsql as $$
begin
 if p_role not in ('admin','expert') or length(p_pin)<8 then raise exception 'rôle invalide ou PIN trop court (8 caractères minimum)'; end if;
 if p_pin=(select case p_role when 'admin' then 'x' end) then null; end if;
 insert into lx.config(k,v) values(p_role||'_pin_hash',lx.hash(p_pin)) on conflict(k) do update set v=excluded.v;
end $$;
revoke all on all functions in schema lx from public, anon, authenticated;
revoke all on function public.lx_api(text,text,jsonb,jsonb) from public, anon, authenticated;
grant execute on function public.lx_api(text,text,jsonb,jsonb) to service_role;
