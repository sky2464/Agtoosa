// function commentedOut() {}
export class SessionStore {
  open(id: string) { return id; }
}

export class TokenStore {
  open(id: string) { return id + "!"; }
}

export function purge() {
  return 0;
}
