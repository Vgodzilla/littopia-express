-- Logique du jeu (même API que le serveur Node.js). Appelée uniquement par la fonction Edge « api » (rôle service_role).
create function lx.now_ms() returns bigint language sql stable as $$ select (extract(epoch from clock_timestamp())*1000)::bigint $$;
create function lx.resp(st int, b jsonb) returns jsonb language sql immutable as $$ select jsonb_build_object('status',st,'body',b) $$;
create function lx.clean(t text) returns text language sql immutable as $$ select left(btrim(regexp_replace(coalesce(t,''),'\s+',' ','g')),60) $$;
create function lx.hash(p text) returns text language sql stable as $$ select encode(extensions.digest(p||(select v from lx.config where k='salt'),'sha256'),'hex') $$;
create function lx.clock(s lx.sessions) returns jsonb language plpgsql stable as $$
declare el double precision; m double precision; st int;
begin
 el:=s.elapsed_ms+case when s.state='running' then (lx.now_ms()-s.started_at) else 0 end; el:=least(el,1200000); m:=el/60000;
 st:=case when s.state='lobby' then 0 when s.state='finished' then 8 when m<2 then 1 when m<4 then 2 when m<8 then 3 when m<14 then 5 when m<17 then 6 else 7 end;
 return jsonb_build_object('state',s.state,'elapsedMs',floor(el),'remainingMs',floor(1200000-el),'eventInMs',greatest(0,floor(480000-el)),'step',st,'eventDue',el>=480000,'eventRevealed',s.event_revealed,'finished',(el>=1200000 or s.state='finished'));
end $$;
create function lx.card_json(cid text) returns jsonb language sql stable as $$ select to_jsonb(c) from lx.cards c where c.id=cid $$;
create function lx.team_view(sid int, t text) returns jsonb language sql stable as $$
 select jsonb_build_object('name',t,'picks',coalesce(jsonb_agg(p.measure_id order by p.picked_at),'[]'::jsonb),'budget',5,'used',coalesce(sum(m.cost),0),'left',5-coalesce(sum(m.cost),0))
 from lx.team_picks p join lx.measures m on m.id=p.measure_id where p.session_id=sid and p.team=t $$;
create function lx.picks_of(sid int) returns jsonb language sql stable as $$ select jsonb_build_object('bleue',lx.team_view(sid,'bleue')->'picks','verte',lx.team_view(sid,'verte')->'picks') $$;
create function lx.fiche_of(sid int) returns jsonb language sql stable as $$
 select coalesce((select jsonb_build_object('measures',f.measures,'plan10',f.plan10,'plan20',f.plan20,'compromis',f.compromis,'desaccord',f.desaccord,'scores',f.scores,'validated',f.validated,'updatedAt',f.updated_at) from lx.fiche f where f.session_id=sid),
  jsonb_build_object('measures','[]'::jsonb,'plan10','','plan20','','compromis','','desaccord','','scores','{}'::jsonb,'validated',false,'updatedAt',null)) $$;
create function lx.ord(uid int, qn int) returns text[] language sql stable as $$ select array_agg(l order by md5('lx:'||uid||':'||qn||':'||l)) from unnest(array['A','B','C','D']) l $$;

create function lx.join_s(b jsonb) returns jsonb language plpgsql as $$
declare v_code text:=upper(lx.clean(b->>'code')); v_pre text:=lx.clean(b->>'prenom'); v_nom text:=lx.clean(b->>'nom'); s lx.sessions; c lx.cards; v_tok text; v_try int:=0;
begin
 if v_code='' or v_pre='' or v_nom='' then return lx.resp(400,'{"error":"champs_obligatoires"}'); end if;
 select * into s from lx.sessions where code=v_code for update; if not found then return lx.resp(404,'{"error":"session_introuvable"}'); end if;
 loop
  select * into c from lx.cards where id not in (select card_id from lx.users where session_id=s.id) order by random() limit 1;
  if not found then insert into lx.alerts(session_id,msg) values(s.id,'paquet épuisé : '||v_pre||' '||v_nom); return lx.resp(409,'{"error":"paquet_epuise"}'); end if;
  v_tok:=encode(extensions.gen_random_bytes(24),'hex');
  begin insert into lx.users(session_id,prenom,nom,token,card_id) values(s.id,v_pre,v_nom,v_tok,c.id); exit;
  exception when unique_violation then v_try:=v_try+1; if v_try>5 then raise; end if; end;
 end loop;
 return lx.resp(201,jsonb_build_object('token',v_tok,'user',jsonb_build_object('prenom',v_pre,'nom',v_nom),'card',to_jsonb(c)));
end $$;
create function lx.me_s(t text) returns jsonb language plpgsql as $$
declare u lx.users; s lx.sessions;
begin
 select * into u from lx.users where token=t and t<>''; if not found then return lx.resp(401,'{"error":"non_authentifie"}'); end if;
 update lx.users set last_seen=lx.now_ms() where id=u.id; select * into s from lx.sessions where id=u.session_id;
 return lx.resp(200,jsonb_build_object('user',jsonb_build_object('prenom',u.prenom,'nom',u.nom,'team',u.team,'jpeGroup',u.jpe_group),'card',lx.card_json(u.card_id),'team',case when u.team is null then null else lx.team_view(s.id,u.team) end,'clock',lx.clock(s)));
end $$;
create function lx.select_s(t text, b jsonb) returns jsonb language plpgsql as $$
declare u lx.users; v jsonb; v_m text:=b->>'measure'; v_on boolean; v_cost int; v_has boolean;
begin
 select * into u from lx.users where token=t and t<>''; if not found then return lx.resp(401,'{"error":"non_authentifie"}'); end if;
 if u.team is null then return lx.resp(409,'{"error":"pas_d_equipe"}'); end if;
 select cost into v_cost from lx.measures where id=v_m;
 if v_cost is null or jsonb_typeof(b->'on')<>'boolean' then return lx.resp(400,'{"error":"mesure_ou_valeur_invalide"}'); end if;
 v_on:=(b->>'on')::boolean; perform 1 from lx.sessions where id=u.session_id for update;
 v:=lx.team_view(u.session_id,u.team); v_has:=jsonb_exists(v->'picks',v_m);
 if v_on and not v_has then
  if (v->>'used')::int+v_cost>5 then return lx.resp(409,v||'{"error":"budget_depasse"}'); end if;
  insert into lx.team_picks(session_id,team,measure_id) values(u.session_id,u.team,v_m);
 elsif not v_on and v_has then delete from lx.team_picks where session_id=u.session_id and team=u.team and measure_id=v_m; end if;
 return lx.resp(200,lx.team_view(u.session_id,u.team));
end $$;
create function lx.fiche_get(t text) returns jsonb language plpgsql stable as $$
declare u lx.users;
begin select * into u from lx.users where token=t and t<>''; if not found then return lx.resp(401,'{"error":"non_authentifie"}'); end if;
 return lx.resp(200,jsonb_build_object('fiche',lx.fiche_of(u.session_id),'picks',lx.picks_of(u.session_id))); end $$;
create function lx.fiche_put(t text, b jsonb) returns jsonb language plpgsql as $$
declare u lx.users; f jsonb; k text; v jsonb; v_sc jsonb;
begin
 select * into u from lx.users where token=t and t<>''; if not found then return lx.resp(401,'{"error":"non_authentifie"}'); end if;
 perform 1 from lx.sessions where id=u.session_id for update; f:=lx.fiche_of(u.session_id);
 if (f->>'validated')::boolean then return lx.resp(409,'{"error":"fiche_validee"}'); end if;
 if jsonb_exists(b,'measures') then
  if jsonb_typeof(b->'measures')<>'array' or jsonb_array_length(b->'measures')>3 then return lx.resp(400,'{"error":"mesures_invalides"}'); end if;
  if (select count(*)<>count(distinct x) or count(*)<>count(*) filter (where x in (select id from lx.measures)) from jsonb_array_elements_text(b->'measures') x) then return lx.resp(400,'{"error":"mesures_invalides"}'); end if;
  f:=f||jsonb_build_object('measures',b->'measures');
 end if;
 foreach k in array array['plan10','plan20','compromis','desaccord'] loop
  if jsonb_exists(b,k) then if jsonb_typeof(b->k)<>'string' or length(b->>k)>1500 then return lx.resp(400,'{"error":"texte_invalide"}'); end if; f:=f||jsonb_build_object(k,b->>k); end if;
 end loop;
 if jsonb_exists(b,'scores') then
  if jsonb_typeof(b->'scores')<>'object' then return lx.resp(400,'{"error":"notes_invalides"}'); end if;
  v_sc:=f->'scores';
  for k,v in select * from jsonb_each(b->'scores') loop
   if not (k=any(array['securite','environnement','activites','justice','faisabilite'])) or jsonb_typeof(v)<>'number' or v::text !~ '^[1-5]$' then return lx.resp(400,'{"error":"notes_invalides"}'); end if;
   v_sc:=v_sc||jsonb_build_object(k,v);
  end loop;
  f:=f||jsonb_build_object('scores',v_sc);
 end if;
 insert into lx.fiche(session_id,measures,plan10,plan20,compromis,desaccord,scores,updated_at) values(u.session_id,f->'measures',f->>'plan10',f->>'plan20',f->>'compromis',f->>'desaccord',f->'scores',now())
 on conflict(session_id) do update set measures=excluded.measures,plan10=excluded.plan10,plan20=excluded.plan20,compromis=excluded.compromis,desaccord=excluded.desaccord,scores=excluded.scores,updated_at=now();
 return lx.resp(200,jsonb_build_object('fiche',lx.fiche_of(u.session_id)));
end $$;
create function lx.qcm_s(t text, b jsonb, answer boolean) returns jsonb language plpgsql as $$
declare u lx.users; s lx.sessions; x lx.qcm_q; o text[]; good text; a lx.qcm_a; v_ok int; v_q int; v_ch text; arr jsonb:='[]'; ans jsonb;
begin
 select * into u from lx.users where token=t and t<>''; if not found then return lx.resp(401,'{"error":"non_authentifie"}'); end if;
 select * into s from lx.sessions where id=u.session_id;
 if (lx.clock(s)->>'step')::int<7 then return lx.resp(403,'{"error":"qcm_non_disponible"}'); end if;
 if not answer then
  for x in select * from lx.qcm_q order by q loop
   o:=lx.ord(u.id,x.q); select * into a from lx.qcm_a where user_id=u.id and q=x.q;
   if found then ans:=jsonb_build_object('choice',a.choice,'correct',a.correct=1,'bonne',chr(64+array_position(o,x.bonne)),'explication',x.explication); else ans:=null; end if;
   arr:=arr||jsonb_build_array(jsonb_build_object('q',x.q,'titre',x.titre,'question',x.question,'options',jsonb_build_object('A',x.opts->>o[1],'B',x.opts->>o[2],'C',x.opts->>o[3],'D',x.opts->>o[4]),'answer',ans));
  end loop;
  return lx.resp(200,jsonb_build_object('questions',arr,'score',coalesce((select sum(correct) from lx.qcm_a where user_id=u.id),0),'total',(select count(*) from lx.qcm_q)));
 end if;
 if jsonb_typeof(b->'q')<>'number' then return lx.resp(400,'{"error":"reponse_invalide"}'); end if;
 v_q:=(b->>'q')::numeric::int; v_ch:=b->>'choice'; select * into x from lx.qcm_q where q=v_q;
 if not found or v_ch is null or not (v_ch=any(array['A','B','C','D'])) then return lx.resp(400,'{"error":"reponse_invalide"}'); end if;
 good:=chr(64+array_position(lx.ord(u.id,x.q),x.bonne)); select * into a from lx.qcm_a where user_id=u.id and q=x.q;
 if found then return lx.resp(409,jsonb_build_object('error','deja_repondu','correct',a.correct=1,'bonne',good,'explication',x.explication)); end if;
 v_ok:=case when v_ch=good then 1 else 0 end; insert into lx.qcm_a(user_id,q,choice,correct) values(u.id,x.q,v_ch,v_ok);
 return lx.resp(200,jsonb_build_object('correct',v_ok=1,'bonne',good,'explication',x.explication));
end $$;
