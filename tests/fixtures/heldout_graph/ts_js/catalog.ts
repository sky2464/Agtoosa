// Held-out fixture: not used for tuning parsers.
export interface Product {
  id: string;
}

export class Catalog {
  private items: Product[] = [];

  add(p: Product): void {
    this.items.push(p);
  }

  find(id: string): Product | undefined {
    return lookup(this.items, id);
  }
}

export function lookup(items: Product[], id: string): Product | undefined {
  return items.find((i) => i.id === id);
}
