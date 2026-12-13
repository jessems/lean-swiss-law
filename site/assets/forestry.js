export const storyId = "CH-e2355d5f21b139";
export const sources = [
  ["de","Unter ","10 000 Franken"," werden keine Darlehen gewährt.",27],
  ["fr","Il ne sera pas accordé de prêt inférieur à ","1000 francs",".",28],
  ["it","Non si concedono mutui inferiori a franchi ","10.000.–",".",28],
];
export const pdf = (l, page) => `https://fedlex.data.admin.ch/filestore/fedlex.data.admin.ch/eli/cc/1992/2538_2538_2538/20250801/${l}/pdf-a/fedlex-data-admin-ch-eli-cc-1992-2538_2538_2538-20250801-${l}-pdf-a${l==="fr"?"-1":""}.pdf#page=${page}`;
