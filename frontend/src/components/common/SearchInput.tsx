interface SearchInputProps {
  value: string;
  placeholder?: string;
  onChange: (value: string) => void;
}

export function SearchInput({ value, placeholder = "Search", onChange }: SearchInputProps) {
  return (
    <input
      value={value}
      placeholder={placeholder}
      onChange={(event) => onChange(event.target.value)}
      className="w-full rounded-md border border-line bg-white px-3 py-2 text-sm outline-none focus:border-accent"
      type="search"
    />
  );
}
