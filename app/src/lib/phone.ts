/** Show +639171234567 as "+63 917 123 4567" (the wireframes' format). */
export function formatPhone(phone: string): string {
  const match = /^\+63(\d{3})(\d{3})(\d{4})$/.exec(phone);
  return match ? `+63 ${match[1]} ${match[2]} ${match[3]}` : phone;
}
