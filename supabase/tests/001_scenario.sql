-- Test de bout en bout de la logique du jeu (à exécuter dans Supabase > SQL Editor APRÈS la migration et init_pins).
-- Aucune donnée n'est conservée : le test se termine volontairement par une erreur qui annule tout, dont le message donne le résultat.
create or replace function pg_temp.api(m text, p text, b jsonb default '{}'::jsonb, h jsonb default '{}'::jsonb) returns jsonb language sql as $$ select public.lx_api(m,p,b,h) $$;
do $$
declare
 ad jsonb:='{"x-admin-pin":"TestAdmin-0001","x-lx-ip":"t1"}'; ex jsonb:='{"x-expert-pin":"TestExpert-0001","x-lx-ip":"t1"}';
 r jsonb; code text; toks text[]:='{}'; cards text[]:='{}'; ids int[]; n int:=0; i int; e1 numeric; e2 numeric; tb text; sc int:=0; nt text;
begin
 perform lx.set_pin('admin','TestAdmin-0001'); perform lx.set_pin('expert','TestExpert-0001');
 r:=pg_temp.api('GET','/api/admin/ping','{}','{"x-admin-pin":"mauvais","x-lx-ip":"t9"}'); assert r->>'status'='401','mauvais PIN'; n:=n+1;
 r:=pg_temp.api('GET','/api/admin/ping','{}',ad); assert r->'body'->>'role'='admin','PIN organisateur'; n:=n+1;
 r:=pg_temp.api('GET','/api/admin/ping','{}',ex); assert r->>'status'='401','PIN expert refusé sur route organisateur'; n:=n+1;
 r:=pg_temp.api('POST','/api/expert/sessions','{}',ex); assert r->>'status'='403','l''expert ne crée pas de session'; n:=n+1;
 r:=pg_temp.api('POST','/api/admin/sessions','{}',ad); assert r->>'status'='201','création de session'; code:=r->'body'->>'code'; n:=n+1;
 r:=pg_temp.api('POST','/api/join',jsonb_build_object('code','ZZZZZZ','prenom','A','nom','B')); assert r->>'status'='404','mauvais code de session'; n:=n+1;
 for i in 1..8 loop
  r:=pg_temp.api('POST','/api/join',jsonb_build_object('code',lower(code),'prenom','P'||i,'nom','Test')); assert r->>'status'='201','inscription '||i;
  toks:=toks||(r->'body'->>'token'); cards:=cards||(r->'body'->'card'->>'id');
 end loop;
 assert (select count(distinct x) from unnest(cards) x)=8,'8 cartes distinctes'; n:=n+1;
 r:=pg_temp.api('POST','/api/join',jsonb_build_object('code',code,'prenom','Neuf','nom','Test')); assert r->>'status'='409' and r->'body'->>'error'='paquet_epuise','paquet épuisé'; n:=n+1;
 r:=pg_temp.api('GET','/api/me','{}',jsonb_build_object('authorization','Bearer '||toks[3])); assert r->>'status'='200' and r->'body'->'card'->>'id'=cards[3],'la carte est conservée'; n:=n+1;
 r:=pg_temp.api('GET','/api/me','{}','{"authorization":"Bearer faux"}'); assert r->>'status'='401','jeton invalide'; n:=n+1;
 r:=pg_temp.api('GET','/api/admin/sessions/'||code,'{}',ad); assert jsonb_array_length(r->'body'->'participants')=8 and (r->'body'->>'cardsLeft')::int=0,'8 inscrits'; n:=n+1;
 select array_agg((x->>'id')::int order by (x->>'id')::int) into ids from jsonb_array_elements(r->'body'->'participants') x;
 for i in 1..4 loop r:=pg_temp.api('PUT','/api/admin/users/'||ids[i]||'/team','{"team":"bleue"}',ad); assert r->>'status'='200','équipe bleue'; end loop;
 r:=pg_temp.api('PUT','/api/admin/users/'||ids[5]||'/team','{"team":"bleue"}',ad); assert r->>'status'='409','5e membre refusé'; n:=n+1;
 for i in 5..8 loop r:=pg_temp.api('PUT','/api/admin/users/'||ids[i]||'/team','{"team":"verte"}',ad); assert r->>'status'='200','équipe verte'; end loop;
 tb:='Bearer '||toks[1]; nt:=null;
 r:=pg_temp.api('POST','/api/team/select','{"measure":"digues","on":true}',jsonb_build_object('authorization',tb)); assert r->'body'->>'left'='3','budget 3'; n:=n+1;
 r:=pg_temp.api('POST','/api/team/select','{"measure":"zones_humides","on":true}',jsonb_build_object('authorization',tb)); assert r->'body'->>'left'='1','budget 1';
 r:=pg_temp.api('POST','/api/team/select','{"measure":"repli","on":true}',jsonb_build_object('authorization',tb)); assert r->>'status'='409' and r->'body'->>'error'='budget_depasse','dépassement refusé'; n:=n+1;
 r:=pg_temp.api('POST','/api/team/select','{"measure":"repli","on":true}',jsonb_build_object('authorization','Bearer '||toks[5])); assert r->'body'->>'left'='2','budget indépendant de l''autre équipe'; n:=n+1;
 r:=pg_temp.api('POST','/api/team/select','{"measure":"digues","on":false}',jsonb_build_object('authorization',tb)); assert r->'body'->>'left'='3','retrait'; n:=n+1;
 r:=pg_temp.api('POST','/api/admin/sessions/'||code||'/start','{}',ad); assert r->>'status'='200' and r->'body'->'clock'->>'step'='1','démarrage'; n:=n+1;
 r:=pg_temp.api('POST','/api/expert/sessions/'||code||'/pause','{}',ex); assert r->>'status'='200','pause par l''expert';
 e1:=(pg_temp.api('GET','/api/me','{}',jsonb_build_object('authorization',tb))->'body'->'clock'->>'elapsedMs')::numeric; perform pg_sleep(0.5);
 e2:=(pg_temp.api('GET','/api/me','{}',jsonb_build_object('authorization',tb))->'body'->'clock'->>'elapsedMs')::numeric; assert e1=e2,'temps figé en pause'; n:=n+1;
 r:=pg_temp.api('POST','/api/expert/sessions/'||code||'/resume','{}',ex); perform pg_sleep(0.5);
 e2:=(pg_temp.api('GET','/api/me','{}',jsonb_build_object('authorization',tb))->'body'->'clock'->>'elapsedMs')::numeric; assert e2>e1+300,'reprise'; n:=n+1;
 r:=pg_temp.api('POST','/api/expert/sessions/'||code||'/reveal-event','{}',ex); assert r->>'status'='200','événement révélé';
 r:=pg_temp.api('POST','/api/expert/sessions/'||code||'/reveal-event','{}',ex); assert r->>'status'='409','événement non rejoué'; n:=n+1;
 r:=pg_temp.api('PUT','/api/fiche','{"measures":["digues","dunes","repli","activites"]}',jsonb_build_object('authorization',tb)); assert r->>'status'='400','4 mesures refusées'; n:=n+1;
 r:=pg_temp.api('PUT','/api/fiche','{"scores":{"securite":6}}',jsonb_build_object('authorization',tb)); assert r->>'status'='400','note 6 refusée'; n:=n+1;
 r:=pg_temp.api('PUT','/api/fiche','{"measures":["digues","dunes","repli"],"plan10":"Entretien et dunes","scores":{"securite":4}}',jsonb_build_object('authorization',tb)); assert r->>'status'='200','fiche enregistrée';
 r:=pg_temp.api('GET','/api/fiche','{}',jsonb_build_object('authorization','Bearer '||toks[7])); assert r->'body'->'fiche'->>'plan10'='Entretien et dunes' and r->'body'->'fiche'->'scores'->>'securite'='4','fiche partagée entre équipes'; n:=n+1;
 r:=pg_temp.api('POST','/api/expert/sessions/'||code||'/validate-fiche','{}',ex); assert r->>'status'='200','validation par l''expert';
 r:=pg_temp.api('PUT','/api/fiche','{"plan20":"x"}',jsonb_build_object('authorization',tb)); assert r->'body'->>'error'='fiche_validee','lecture seule'; n:=n+1;
 r:=pg_temp.api('GET','/api/qcm','{}',jsonb_build_object('authorization',tb)); assert r->>'status'='403','QCM fermé avant la 17e minute'; n:=n+1;
 for i in 1..7 loop exit when ((pg_temp.api('GET','/api/me','{}',jsonb_build_object('authorization',tb))->'body'->'clock'->>'step')::int)>=7; perform pg_temp.api('POST','/api/expert/sessions/'||code||'/next','{}',ex); end loop;
 r:=pg_temp.api('GET','/api/qcm','{}',jsonb_build_object('authorization',tb)); assert r->>'status'='200' and jsonb_array_length(r->'body'->'questions')=5,'QCM ouvert'; assert position('"bonne"' in (r->'body')::text)=0,'bonne réponse non divulguée'; n:=n+1;
 for i in 1..5 loop r:=pg_temp.api('POST','/api/qcm/answer',jsonb_build_object('q',i,'choice','B'),jsonb_build_object('authorization',tb)); assert r->>'status'='200','réponse '||i; if (r->'body'->>'correct')::boolean then sc:=sc+1; end if; end loop;
 r:=pg_temp.api('POST','/api/qcm/answer','{"q":1,"choice":"C"}',jsonb_build_object('authorization',tb)); assert r->>'status'='409','une seule réponse par question'; n:=n+1;
 r:=pg_temp.api('GET','/api/qcm','{}',jsonb_build_object('authorization',tb)); assert (r->'body'->>'score')::int=sc,'score enregistré'; n:=n+1;
 assert (select count(distinct lx.ord(u.id,1)::text) from lx.users u join lx.sessions s on s.id=u.session_id where s.code=code)>=3,'ordres de réponses différents'; n:=n+1;
 r:=pg_temp.api('POST','/api/expert/sessions/'||code||'/finish','{}',ex); assert r->'body'->'clock'->>'state'='finished' and r->'body'->'clock'->>'step'='8','fin de partie'; n:=n+1;
 r:=pg_temp.api('PUT','/api/admin/users/'||ids[2]||'/group','{"group":"Master 2 UAE"}',ad); r:=pg_temp.api('POST','/api/admin/users/'||ids[2]||'/reissue','{}',ad); assert r->>'status'='200','réémission du jeton';
 assert pg_temp.api('GET','/api/me','{}',jsonb_build_object('authorization','Bearer '||toks[2]))->>'status'='401','ancien jeton invalide'; n:=n+1;
 assert pg_temp.api('GET','/api/me','{}',jsonb_build_object('authorization','Bearer '||(r->'body'->>'token')))->>'status'='200','nouveau jeton valide'; n:=n+1;
 assert pg_temp.api('POST','/api/expert/sessions/'||code||'/reset','{"confirm":"'||code||'"}',ex)->>'status'='403','reset réservé à l''organisateur'; n:=n+1;
 assert pg_temp.api('POST','/api/admin/sessions/'||code||'/reset','{"confirm":"NON"}',ad)->>'status'='409','reset sans bonne confirmation'; n:=n+1;
 r:=pg_temp.api('POST','/api/admin/sessions/'||code||'/reset',jsonb_build_object('confirm',code),ad); assert r->>'status'='200','reset confirmé';
 r:=pg_temp.api('GET','/api/admin/sessions/'||code,'{}',ad); assert jsonb_array_length(r->'body'->'participants')=0 and (r->'body'->>'cardsLeft')::int=8,'session vide après reset'; n:=n+1;
 for i in 1..10 loop r:=pg_temp.api('GET','/api/admin/ping','{}','{"x-admin-pin":"mauvais","x-lx-ip":"rl"}'); end loop;
 r:=pg_temp.api('GET','/api/admin/ping','{}','{"x-admin-pin":"mauvais","x-lx-ip":"rl"}'); assert r->>'status'='429','blocage après 10 PIN erronés'; n:=n+1;
 raise exception 'TESTS RÉUSSIS : % contrôles (aucune donnée conservée, le test annule tout)', n;
end $$;
