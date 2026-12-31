-- GTM OS tables. RLS is on with no policies: only the server's direct database login can read or write.
create schema if not exists gtm;

-- One row per record the dashboard keeps: crm_contacts, next_leads, next_dnc, mail_unsub.
create table if not exists gtm.os_documents (
  coll text not null, id text not null, data jsonb not null,
  updated_at timestamptz not null default clock_timestamp(), updated_by text not null default '',
  primary key (coll, id)
);
create index if not exists os_documents_coll_updated on gtm.os_documents(coll, updated_at);
alter table gtm.os_documents enable row level security;

-- LinkedIn connections. Those with status 'icp' are listed as leads.
create table if not exists gtm.li_connections (
  id bigserial primary key, profile_url text not null unique, name text, headline text, title text, company text,
  icp_score integer, status text not null default 'review',   -- icp | maybe | not_icp | review
  override text,                                              -- icp | not_icp: a person's decision
  is_customer boolean not null default false, created_at timestamptz not null default now()
);
create index if not exists li_connections_status on gtm.li_connections(status);
alter table gtm.li_connections enable row level security;
