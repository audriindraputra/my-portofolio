// Fictional documents for the search playground: a food review app's merchants, outlets,
// review posts, users, promos and vouchers. Brands, users and posts are invented; only the
// neighbourhood names are real places. Each document is denormalised the way the index
// stores it, so a search never needs a join.

export const MERCHANTS = [
  { id: "m1", name: "Warung Senja", cuisine: "Indonesian", dishes: "nasi goreng kampung, mie goreng, es teh manis" },
  { id: "m2", name: "Pasta Lumiere", cuisine: "Italian", dishes: "pasta carbonara, aglio olio, lasagna" },
  { id: "m3", name: "Ayam Ranting", cuisine: "Fried chicken", dishes: "ayam geprek, ayam bakar madu" },
  { id: "m4", name: "Sate Bulan", cuisine: "Satay", dishes: "sate taichan, sate ayam madura" },
  { id: "m5", name: "Kopi Teduh", cuisine: "Coffee", dishes: "es kopi susu, croissant, banana bread" },
  { id: "m6", name: "Mie Kilat", cuisine: "Noodles", dishes: "mie ayam jamur, bakso urat" },
  { id: "m7", name: "Dapur Selasih", cuisine: "Healthy", dishes: "salad bowl, chicken rice bowl" },
  { id: "m8", name: "Kedai Lada Hitam", cuisine: "Steak", dishes: "steak lada hitam, nasi goreng lada hitam" },
];

const merchant = (id) => MERCHANTS.find((m) => m.id === id);

// Outlets carry their merchant's name, cuisine and dishes, plus rating and review count.
const OUTLET_ROWS = [
  ["o1", "m1", "Kemang", 4.6, 812],
  ["o2", "m1", "Tebet", 4.4, 530],
  ["o3", "m1", "Bintaro", 4.2, 214],
  ["o4", "m2", "Senopati", 4.7, 965],
  ["o5", "m2", "Pantai Indah Kapuk", 4.5, 402],
  ["o6", "m3", "Margonda", 4.3, 1204],
  ["o7", "m3", "Rawamangun", 4.1, 688],
  ["o8", "m3", "Cibubur", 4.0, 301],
  ["o9", "m4", "Blok M", 4.5, 742],
  ["o10", "m5", "Sudirman", 4.6, 1530],
  ["o11", "m5", "Kemang", 4.4, 870],
  ["o12", "m6", "Kelapa Gading", 4.2, 455],
  ["o13", "m7", "Senayan", 4.5, 389],
  ["o14", "m8", "Menteng", 4.3, 276],
];
export const OUTLETS = OUTLET_ROWS.map(([id, m, area, rating, reviews]) => ({
  id,
  merchant_id: m,
  name: `${merchant(m).name} ${area}`,
  merchant: merchant(m).name,
  area,
  cuisine: merchant(m).cuisine,
  dishes: merchant(m).dishes,
  rating,
  reviews,
}));

const outlet = (id) => OUTLETS.find((o) => o.id === id);

export const USERS = [
  { id: "u1", username: "makan.terus.jkt", name: "Raka", bio: "Hunting nasi goreng across Jakarta", followers: 18400 },
  { id: "u2", username: "pastagirl.id", name: "Nadia", bio: "Pasta, pizza and anything with cheese", followers: 9600 },
  { id: "u3", username: "kulinerhemat", name: "Dimas", bio: "Good food under 50k", followers: 25100 },
  { id: "u4", username: "ngopi.pagi", name: "Sekar", bio: "Coffee shops and quiet corners", followers: 7200 },
  { id: "u5", username: "si.pedas", name: "Bayu", bio: "The spicier the better", followers: 12900 },
  { id: "u6", username: "sehat.enak", name: "Laras", bio: "Healthy bowls that still taste good", followers: 4100 },
];

const user = (id) => USERS.find((u) => u.id === id);

// Review posts, shown like photo posts: dish, caption, outlet, author, likes, rating, date.
const REVIEW_ROWS = [
  ["r1", "o1", "u1", "Nasi goreng kampung", "Smoky, plenty of crackers, the best nasi goreng in Kemang so far", 2410, 5, "2026-11-12", "🍳", 28],
  ["r2", "o2", "u3", "Nasi goreng kampung", "Big portion for the price, a little too salty for me", 860, 4, "2026-10-30", "🍳", 32],
  ["r3", "o14", "u5", "Nasi goreng lada hitam", "Black pepper hits hard, order it extra spicy", 1320, 5, "2026-11-08", "🍛", 18],
  ["r4", "o4", "u2", "Pasta carbonara", "Proper carbonara, egg and cheese, no cream at all", 3150, 5, "2026-11-15", "🍝", 45],
  ["r5", "o5", "u2", "Aglio olio", "Garlicky and light, perfect lunch pasta", 1210, 4, "2026-09-21", "🍝", 52],
  ["r6", "o4", "u3", "Lasagna", "Rich and layered, worth sharing", 640, 4, "2026-10-02", "🧀", 38],
  ["r7", "o6", "u5", "Ayam geprek", "Level 5 sambal is no joke, crispy skin", 4020, 5, "2026-11-17", "🍗", 12],
  ["r8", "o7", "u3", "Ayam bakar madu", "Sweet honey glaze, rice could be warmer", 530, 3, "2026-08-14", "🍗", 22],
  ["r9", "o9", "u1", "Sate taichan", "Viral for a reason, the sambal is addictive", 5230, 5, "2026-11-18", "🍢", 8],
  ["r10", "o9", "u5", "Sate ayam madura", "Thick peanut sauce, generous skewers", 980, 4, "2026-10-11", "🍢", 15],
  ["r11", "o10", "u4", "Es kopi susu", "Creamy palm sugar latte, my morning order", 2870, 5, "2026-11-10", "☕", 30],
  ["r12", "o11", "u4", "Croissant", "Flaky and buttery, pairs well with kopi susu", 1100, 4, "2026-10-25", "🥐", 40],
  ["r13", "o12", "u3", "Mie ayam jamur", "Springy noodles, mushroom topping is generous", 1490, 4, "2026-11-05", "🍜", 35],
  ["r14", "o12", "u1", "Bakso urat", "Chewy beef balls, rich broth", 760, 4, "2026-09-30", "🍲", 25],
  ["r15", "o13", "u6", "Chicken rice bowl", "Healthy but filling, great sauce", 690, 5, "2026-11-02", "🥗", 110],
  ["r16", "o13", "u6", "Salad bowl", "Fresh greens, could use more protein", 410, 3, "2026-08-28", "🥗", 120],
  ["r17", "o3", "u5", "Mie goreng", "Spicy and sweet, classic street style", 590, 4, "2026-10-19", "🍜", 20],
  ["r18", "o8", "u1", "Ayam geprek", "Queue was long but worth it", 1880, 4, "2026-11-14", "🍗", 10],
];
export const REVIEWS = REVIEW_ROWS.map(([id, o, u, dish, caption, likes, rating, date, emoji, hue]) => ({
  id,
  outlet_id: o,
  outlet: outlet(o).name,
  merchant: outlet(o).merchant,
  username: user(u).username,
  dish,
  caption,
  likes,
  rating,
  date,
  emoji,
  hue,
}));

export const PROMOS = [
  { id: "p1", kind: "Promo", title: "Buy 1 get 1 es kopi susu", merchant: "Kopi Teduh", code: "", until: "2026-11-30", claimed: 3400 },
  { id: "p2", kind: "Voucher", title: "20% off pasta on weekdays", merchant: "Pasta Lumiere", code: "PASTA20", until: "2026-12-15", claimed: 1250 },
  { id: "p3", kind: "Promo", title: "Free crackers with every nasi goreng", merchant: "Warung Senja", code: "", until: "2026-12-31", claimed: 2100 },
  { id: "p4", kind: "Voucher", title: "Rp15.000 off ayam geprek", merchant: "Ayam Ranting", code: "GEPREK15", until: "2026-11-25", claimed: 5800 },
  { id: "p5", kind: "Voucher", title: "Double points on healthy bowls", merchant: "Dapur Selasih", code: "SEHAT2X", until: "2026-12-10", claimed: 640 },
  { id: "p6", kind: "Promo", title: "Sate taichan family pack", merchant: "Sate Bulan", code: "", until: "2026-12-05", claimed: 1900 },
];
