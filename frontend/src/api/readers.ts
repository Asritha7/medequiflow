// Wire readers also infer the TypeScript result, keeping validation and caller types together.
export type Reader<T> = (value: unknown) => T;
export type Output<R extends Reader<unknown>> = ReturnType<R>;
export function invalid(): never { throw new TypeError("Unexpected API representation."); }
export function record(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}
export function object<S extends Record<string, Reader<unknown>>>(shape: S) {
  return (value: unknown): { readonly [K in keyof S]: Output<S[K]> } => {
    if (!record(value) || Object.keys(value).length !== Object.keys(shape).length) invalid();
    for (const [key, read] of Object.entries(shape)) {
      if (!Object.hasOwn(value, key)) invalid();
      read(value[key]);
    }
    return value as { readonly [K in keyof S]: Output<S[K]> };
  };
}
export function list<T>(read: Reader<T>) {
  return (value: unknown): readonly T[] => {
    if (!Array.isArray(value)) invalid();
    value.forEach(read);
    return value;
  };
}
export function dictionary<T>(read: Reader<T>) {
  return (value: unknown): Readonly<Record<string, T>> => {
    if (!record(value)) invalid();
    Object.values(value).forEach(read);
    return value as Record<string, T>;
  };
}
export function either<A, B>(a: Reader<A>, b: Reader<B>) {
  return (value: unknown): A | B => { try { return a(value); } catch { return b(value); } };
}
export function nullable<T>(read: Reader<T>) {
  return (value: unknown) => value === null ? null : read(value);
}
export function choice<const T extends readonly (string | number | boolean)[]>(...items: T) {
  return (value: unknown): T[number] => items.some(item => item === value) ? value as T[number] : invalid();
}
export const string = (v: unknown) => typeof v === "string" ? v : invalid();
export const boolean = (v: unknown) => typeof v === "boolean" ? v : invalid();
export const finite = (v: unknown) => typeof v === "number" && Number.isFinite(v) ? v : invalid();
export const integer = (v: unknown) => Number.isSafeInteger(v) ? v as number : invalid();
export function range(min: number, max = Number.MAX_SAFE_INTEGER) {
  return (v: unknown) => integer(v) >= min && integer(v) <= max ? v as number : invalid();
}
export function matching(pattern: RegExp) {
  return (v: unknown) => pattern.test(string(v)) ? v as string : invalid();
}
export const id = matching(/^[A-Za-z0-9_.-]{1,64}$/);
export const domainId = matching(/^[A-Za-z0-9_-]+$/);
export const digest = matching(/^[0-9a-f]{64}$/);
export const fraction = matching(/^-?\d+(?:\/[1-9]\d*)?$/);
export function date(v: unknown) {
  const text = matching(/^\d{4}-\d{2}-\d{2}$/)(v);
  const parsed = new Date(text);
  return Number.isFinite(parsed.getTime()) && parsed.toISOString().slice(0, 10) === text ? text : invalid();
}
