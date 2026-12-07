import { FC, useState, useEffect, useMemo, useCallback } from "react";
import { z } from "zod";
import { foncierRepository } from "@/data/foncier.repository";
import { IlotFormModal } from "./IlotFormModal";
import { foncierLotFormSchema, type FoncierLotFormInput, validateFoncierForm } from "@/lib/foncierValidation";
import { useFoncier } from "@/contexts/FoncierContext";
import type { FoncierLotWrite } from "@/types";

interface LotFormModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: () => void;
  initialData?: Partial<FoncierLotFormInput>;
  isLoading?: boolean;
}

export const LotFormModal: FC<LotFormModalProps> = ({
  isOpen,
  onClose,
  onSuccess,
  initialData,
  isLoading = false,
}) => {
  const {
    villages,
    lotissements,
    ilots,
    selectedVillage,
    selectedLotissement,
    selectedIlot,
    publishEvent,
  } = useFoncier();

  type FormState = z.input<typeof foncierLotFormSchema>;

  const toDateString = (dateStr: string | null | undefined): string | undefined => {
    if (!dateStr) return undefined;
    const date = new Date(dateStr);
    if (isNaN(date.getTime())) return undefined;
    return date
      .toLocaleDateString("fr-CA", {
        day: "2-digit",
        month: "2-digit",
        year: "numeric",
      })
      .replace(/\//g, "/");
  };

  const emptyFormState = useMemo<FormState>(() => ({
    numero_lot: "",
    numero_ilot: "",
    nom_lotissement: "",
    village: "",
    ilot_id: undefined,
    quartier: undefined,
    commune: undefined,
    departement: undefined,
    region: undefined,
    superficie: "",
    proprietaire_nom: "",
    proprietaire_prenom: undefined,
    proprietaire_naissance_date: undefined,
    proprietaire_naissance_lieu: undefined,
    proprietaire_cni_numero: undefined,
    proprietaire_cni_date: undefined,
    proprietaire_cni_lieu: undefined,
    proprietaire_profession: undefined,
    proprietaire_telephone: undefined,
    proprietaire_client_id: undefined,
    chef_village: undefined,
    arrete_prefectoral: undefined,
    arrete_date: undefined,
    statut: "actif",
    date_cession: undefined,
    prix_cession: undefined,
    latitude: undefined,
    longitude: undefined,
    gps_precision: undefined,
    limite_nord_lat: undefined,
    limite_nord_lng: undefined,
    limite_sud_lat: undefined,
    limite_sud_lng: undefined,
    limite_est_lat: undefined,
    limite_est_lng: undefined,
    limite_ouest_lat: undefined,
    limite_ouest_lng: undefined,
    code_barre: undefined,
    notes: undefined,
  }), []);

  const convertOutputToInput = useCallback((data: Partial<FoncierLotFormInput>): FormState => {
    const numToString = (num: number | undefined): string | undefined => {
      return num !== undefined && !isNaN(num) ? String(num) : undefined;
    };

    return {
      ...emptyFormState,
      numero_lot: data.numero_lot ?? "",
      numero_ilot: data.numero_ilot ?? "",
      nom_lotissement: data.nom_lotissement ?? "",
      village: data.village ?? "",
      ilot_id: data.ilot_id ?? undefined,
      village_id: data.village_id ?? undefined,
      lotissement_id: data.lotissement_id ?? undefined,
      quartier: data.quartier ?? undefined,
      commune: data.commune ?? undefined,
      departement: data.departement ?? undefined,
      region: data.region ?? undefined,
      superficie: numToString(data.superficie) ?? "",
      proprietaire_nom: data.proprietaire_nom ?? "",
      proprietaire_prenom: data.proprietaire_prenom ?? undefined,
      proprietaire_naissance_date: toDateString(data.proprietaire_naissance_date),
      proprietaire_naissance_lieu: data.proprietaire_naissance_lieu ?? undefined,
      proprietaire_cni_numero: data.proprietaire_cni_numero ?? undefined,
      proprietaire_cni_date: toDateString(data.proprietaire_cni_date),
      proprietaire_cni_lieu: data.proprietaire_cni_lieu ?? undefined,
      proprietaire_profession: data.proprietaire_profession ?? undefined,
      proprietaire_telephone: data.proprietaire_telephone ?? undefined,
      proprietaire_client_id: data.proprietaire_client_id ?? undefined,
      chef_village: data.chef_village ?? undefined,
      arrete_prefectoral: data.arrete_prefectoral ?? undefined,
      arrete_date: toDateString(data.arrete_date),
      statut: data.statut ?? "actif",
      date_cession: toDateString(data.date_cession),
      prix_cession: numToString(data.prix_cession) ?? undefined,
      latitude: typeof data.latitude === "number" ? String(data.latitude) : undefined,
      longitude: typeof data.longitude === "number" ? String(data.longitude) : undefined,
      gps_precision: typeof data.gps_precision === "number" ? String(data.gps_precision) : undefined,
      limite_nord_lat: typeof data.limite_nord_lat === "number" ? String(data.limite_nord_lat) : undefined,
      limite_nord_lng: typeof data.limite_nord_lng === "number" ? String(data.limite_nord_lng) : undefined,
      limite_sud_lat: typeof data.limite_sud_lat === "number" ? String(data.limite_sud_lat) : undefined,
      limite_sud_lng: typeof data.limite_sud_lng === "number" ? String(data.limite_sud_lng) : undefined,
      limite_est_lat: typeof data.limite_est_lat === "number" ? String(data.limite_est_lat) : undefined,
      limite_est_lng: typeof data.limite_est_lng === "number" ? String(data.limite_est_lng) : undefined,
      limite_ouest_lat: typeof data.limite_ouest_lat === "number" ? String(data.limite_ouest_lat) : undefined,
      limite_ouest_lng: typeof data.limite_ouest_lng === "number" ? String(data.limite_ouest_lng) : undefined,
      code_barre: data.code_barre ?? undefined,
      notes: data.notes ?? undefined,
    };
  }, [emptyFormState]);

  const [formData, setFormData] = useState<FormState>(() => {
    if (!initialData) return emptyFormState;
    return convertOutputToInput(initialData);
  });

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Référence pour dédupliquer les réponses réseau (éviter écrasement si village change entre-temps)
  // Sélections en cascade (Village → Lotissement → Îlot)
  const [selectedVillageId, setSelectedVillageId] = useState<string | undefined>(undefined);
  const [selectedLotissementId, setSelectedLotissementId] = useState<string | undefined>(undefined);
  const [selectedIlotId, setSelectedIlotId] = useState<string | undefined>(undefined);
  const [ilotModalOpen, setIlotModalOpen] = useState(false);

  const filteredLotissements = useMemo(
    () => lotissements.filter((l) => !selectedVillageId || l.village_id === selectedVillageId),
    [lotissements, selectedVillageId],
  );
  const filteredIlots = useMemo(
    () => ilots.filter((i) => !selectedLotissementId || i.lotissement_id === selectedLotissementId),
    [ilots, selectedLotissementId],
  );

  // Pré-remplir la cascade depuis les props (barre d'outils) ou initialData (édition)
  useEffect(() => {
    if (!isOpen) return;
    if (initialData) {
      setFormData(convertOutputToInput(initialData));
      const id = initialData.ilot_id || initialData.village_id || null;
      setSelectedIlotId(id ? String(id) : undefined);
      setSelectedLotissementId(initialData.lotissement_id ? String(initialData.lotissement_id) : undefined);
      setSelectedVillageId(initialData.village_id ? String(initialData.village_id) : undefined);
    } else {
      setFormData(emptyFormState);
      setSelectedVillageId(selectedVillage ? String(selectedVillage) : undefined);
      setSelectedLotissementId(selectedLotissement ? String(selectedLotissement) : undefined);
      setSelectedIlotId(selectedIlot ? String(selectedIlot) : undefined);
    }
    setError(null);
  }, [convertOutputToInput, emptyFormState, initialData, isOpen, selectedVillage, selectedLotissement, selectedIlot]);

  // Cascade : réinitialiser les enfants quand un parent change
  useEffect(() => {
    setSelectedLotissementId(undefined);
    setSelectedIlotId(undefined);
    setFormData((prev) => ({ ...prev, nom_lotissement: "", numero_ilot: "", village: "", ilot_id: undefined }));
  }, [selectedVillageId]);

  useEffect(() => {
    setSelectedIlotId(undefined);
    setFormData((prev) => ({ ...prev, numero_ilot: "", ilot_id: undefined }));
  }, [selectedLotissementId]);

  // Pré-remplir les champs village depuis le sélection depuis le contexte
  useEffect(() => {
    if (!isOpen || !selectedVillageId) return;
    // En mode édition (initialData fourni), n'écraser rien
    if (initialData) return;

    // Le village sélectionné dans le contexte
    const village = villages.find((v) => v.id === selectedVillageId);
    if (!village) return;

    setFormData((prev) => ({
      ...prev,
      // Ne remplir que si vide (respecter une saisie manuelle déjà effectuée)
      chef_village: prev.chef_village || village.chef_nom || "",
      arrete_prefectoral: prev.arrete_prefectoral || village.arrete_prefectoral || "",
      arrete_date: prev.arrete_date || toDateString(village.arrete_date) || undefined,
      region: prev.region || village.region || "",
      departement: prev.departement || village.departement || "",
      commune: prev.commune || village.commune || "",
    }));
  }, [isOpen, selectedVillageId, villages]);

  const handleChange = <K extends keyof FormState>(field: K, value: FormState[K]) => {
    setFormData((prev: FormState) => ({
      ...prev,
      [field]: value,
    }));
    if (error) setError(null);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);

    const validationResult = validateFoncierForm(formData);
    if (!validationResult.success) {
      const firstError = Object.values(validationResult.errors ?? {})[0];
      setError(firstError || "Validation failed");
      setLoading(false);
      return;
    }

    try {
      const parsedData = validationResult.parsedData;
      if (!parsedData) throw new Error("No parsed data from validation");

      const optionalNumber = (value: string | null | undefined) =>
        value ? Number(value) : undefined;
      const saveData: FoncierLotWrite = {
        numero_lot: parsedData.numero_lot,
        superficie: parsedData.superficie,
        statut: parsedData.statut || "actif",
        ilot_id: selectedIlotId ?? parsedData.ilot_id ?? undefined,
        proprietaire_client_id: parsedData.proprietaire_client_id,
        proprietaire_nom: parsedData.proprietaire_nom,
        proprietaire_prenom: parsedData.proprietaire_prenom,
        proprietaire_naissance_date: parsedData.proprietaire_naissance_date,
        proprietaire_naissance_lieu: parsedData.proprietaire_naissance_lieu,
        proprietaire_cni_numero: parsedData.proprietaire_cni_numero,
        proprietaire_cni_date: parsedData.proprietaire_cni_date,
        proprietaire_cni_lieu: parsedData.proprietaire_cni_lieu,
        proprietaire_profession: parsedData.proprietaire_profession,
        proprietaire_telephone: parsedData.proprietaire_telephone,
        chef_village: parsedData.chef_village,
        arrete_prefectoral: parsedData.arrete_prefectoral,
        arrete_date: parsedData.arrete_date,
        date_cession: parsedData.date_cession,
        prix_cession: parsedData.prix_cession,
        gps_lat: optionalNumber(parsedData.latitude),
        gps_lng: optionalNumber(parsedData.longitude),
        gps_precision: optionalNumber(parsedData.gps_precision),
        notes: parsedData.notes,
        village: parsedData.village,
        nom_lotissement: parsedData.nom_lotissement,
        numero_ilot: parsedData.numero_ilot,
        commune: parsedData.commune,
        departement: parsedData.departement,
        region: parsedData.region,
      };

      const result = await foncierRepository.saveLot(saveData, false);
      if (result.error) throw result.error;

      onSuccess();
      onClose();
    } catch (err: any) {
      console.error("Error saving lot:", err);
      setError(err.message || "Unexpected error");
    } finally {
      setLoading(false);
    }
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm">
      <div className="relative w-full max-w-2xl mx-4 sm:mx-0 max-h-[90vh] overflow-y-auto">
        <div className="bg-white rounded-lg shadow-lg w-full max-w-[500px]">
          <div className="flex items-center justify-between p-4 border-b rounded-t-lg">
            <h3 className="text-lg font-semibold text-gray-900">
              {initialData ? "Modifier le lot" : "Nouveau lot foncier"}
            </h3>
            <button onClick={onClose} className="text-gray-500 hover:text-gray-700 text-2xl leading-none">
              ×
            </button>
          </div>
          <form onSubmit={handleSubmit} className="p-6 space-y-6">
            {error && (
              <div className="p-4 bg-red-50 border border-red-200 rounded-lg text-sm text-red-700">
                {error}
              </div>
            )}
            <div className="space-y-4">
              {/* Lot Information */}
              <div>
                <h4 className="font-medium text-gray-700 mb-2">Informations du lot</h4>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Village *</label>
                  <select
                    value={selectedVillageId ?? ""}
                    onChange={(e) => {
                      const id = e.target.value || undefined;
                      setSelectedVillageId(id);
                      // Publier événement pour les autres formulaires
                      publishEvent("village:select", id);
                      const village = villages.find((v) => v.id === id);
                      handleChange("village", village ? village.nom : "");
                      handleChange("nom_lotissement", "");
                      handleChange("numero_ilot", "");
                      handleChange("ilot_id", undefined);
                      // Re-remplir les champs dérivés du village depuis le nouveau village sélectionné
                      if (village) {
                        handleChange("chef_village", village.chef_nom ?? "");
                        handleChange("arrete_prefectoral", village.arrete_prefectoral ?? "");
                        handleChange("arrete_date", toDateString(village.arrete_date) ?? undefined);
                        handleChange("region", village.region ?? "");
                        handleChange("departement", village.departement ?? "");
                        handleChange("commune", village.commune ?? "");
                      }
                    }}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                  >
                    <option value="">Sélectionner un village</option>
                    {villages.map((v) => (
                      <option key={v.id} value={v.id}>
                        {v.nom}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Lotissement *</label>
                  <select
                    value={selectedLotissementId ?? ""}
                    disabled={!selectedVillageId}
                    onChange={(e) => {
                      const id = e.target.value || undefined;
                      setSelectedLotissementId(id);
                      // Publier événement pour les autres formulaires
                      publishEvent("lotissement:select", id);
                      const lotissement = lotissements.find((l) => l.id === id);
                      handleChange("nom_lotissement", lotissement ? lotissement.nom : "");
                      handleChange("numero_ilot", "");
                      handleChange("ilot_id", undefined);
                    }}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                  >
                    <option value="">Sélectionner un village d'abord</option>
                    {filteredLotissements.map((l) => (
                      <option key={l.id} value={l.id}>
                        {l.nom}
                      </option>
                    ))}
                  </select>
                  {!selectedVillageId && filteredLotissements.length === 0 && (
                    <p className="text-xs text-gray-500 mt-1">
                      Sélectionnez un village pour voir les lotissements.
                    </p>
                  )}
                </div>
                <div>
  <div className="flex items-end gap-2">
    <div className="flex-1">
      <label className="block text-sm font-medium text-gray-700 mb-1">Îlot *</label>
      <select
        value={selectedIlotId ?? ""}
        disabled={!selectedLotissementId}
        onChange={(e) => {
          const id = e.target.value || undefined;
          setSelectedIlotId(id);
          // Publier événement pour les autres formulaires
          publishEvent("ilot:select", id);
          const ilot = ilots.find((i) => i.id === id);
          handleChange("numero_ilot", ilot ? ilot.numero : "");
        }}
        className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
      >
        <option value="">Sélectionner un lotissement d'abord</option>
        {filteredIlots.map((i) => (
          <option key={i.id} value={i.id}>
            {i.numero}
          </option>
        ))}
      </select>
    </div>
    <button
      type="button"
      onClick={() => setIlotModalOpen(true)}
      disabled={!selectedLotissementId}
      className="rounded-md border border-blue-300 bg-blue-50 px-3 py-2 text-sm font-medium text-blue-700 hover:bg-blue-100 disabled:opacity-40"
      title={!selectedLotissementId ? "Sélectionnez d'abord un lotissement" : "Créer un nouvel îlot"}
    >
      + Îlot
    </button>
  </div>
  {!selectedLotissementId && filteredIlots.length === 0 && (
    <p className="text-xs text-gray-500 mt-1">Sélectionnez un lotissement pour voir les îlots.</p>
  )}
</div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Numéro de lot *</label>
                  <input
                    type="text"
                    value={formData.numero_lot ?? ""}
                    onChange={(e) => handleChange("numero_lot", e.target.value)}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                    placeholder="Ex: LOT001"
                  />
                </div>
              </div>

              {/* Characteristics */}
              <div>
                <h4 className="font-medium text-gray-700 mb-2">Caractéristiques</h4>
                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Superficie (m²) *</label>
                    <input
                      type="text"
                      value={formData.superficie ?? ""}
                      onChange={(e) => handleChange("superficie", e.target.value.replace(",", "."))}
                      className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                      placeholder="Ex: 500.5"
                    />
                  </div>
                </div>
              </div>

              {/* Owner */}
              <div>
                <h4 className="font-medium text-gray-700 mb-2">Propriétaire</h4>
                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Nom *</label>
                    <input
                      type="text"
                      value={formData.proprietaire_nom ?? ""}
                      onChange={(e) => handleChange("proprietaire_nom", e.target.value)}
                      maxLength={100}
                      className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                      placeholder="Ex: KOUASSI"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Prénom</label>
                    <input
                      type="text"
                      value={formData.proprietaire_prenom ?? ""}
                      onChange={(e) => handleChange("proprietaire_prenom", e.target.value)}
                      className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                      placeholder="Ex: Jean"
                    />
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-4 mt-4">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Date de naissance (JJ/MM/AAAA)</label>
                    <input
                      type="text"
                      value={formData.proprietaire_naissance_date ?? ""}
                      onChange={(e) => handleChange("proprietaire_naissance_date", e.target.value)}
                      className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                      placeholder="Ex: 29/12/1967"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Lieu de naissance</label>
                    <input
                      type="text"
                      value={formData.proprietaire_naissance_lieu ?? ""}
                      onChange={(e) => handleChange("proprietaire_naissance_lieu", e.target.value)}
                      className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                    />
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-4 mt-4">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Numéro CNI</label>
                    <input
                      type="text"
                      value={formData.proprietaire_cni_numero ?? ""}
                      onChange={(e) => handleChange("proprietaire_cni_numero", e.target.value)}
                      className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                      placeholder="Ex: CI 005274109"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Date CNI (JJ/MM/AAAA)</label>
                    <input
                      type="text"
                      value={formData.proprietaire_cni_date ?? ""}
                      onChange={(e) => handleChange("proprietaire_cni_date", e.target.value)}
                      className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                      placeholder="Ex: 15/06/2020"
                    />
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-4 mt-4">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Lieu CNI</label>
                    <input
                      type="text"
                      value={formData.proprietaire_cni_lieu ?? ""}
                      onChange={(e) => handleChange("proprietaire_cni_lieu", e.target.value)}
                      className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                      placeholder="Ex: Abidjan"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Profession</label>
                    <input
                      type="text"
                      value={formData.proprietaire_profession ?? ""}
                      onChange={(e) => handleChange("proprietaire_profession", e.target.value)}
                      className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                      placeholder="Ex: Agriculteur"
                    />
                  </div>
                </div>
                <div className="mt-4">
                  <label className="block text-sm font-medium text-gray-700 mb-1">Téléphone</label>
                  <input
                    type="text"
                    value={formData.proprietaire_telephone ?? ""}
                    onChange={(e) => handleChange("proprietaire_telephone", e.target.value)}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                    placeholder="Ex: 0707084041"
                  />
                </div>
              </div>

              {/* Administrative */}
              <div className="mt-6">
                <h4 className="font-medium text-gray-700 mb-2">Informations administratives</h4>
                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Chef de village</label>
                    <input
                      type="text"
                      value={formData.chef_village ?? ""}
                      readOnly
                      placeholder="Rempli depuis le village sélectionné"
                      className="w-full px-3 py-2 border border-gray-300 rounded-md bg-gray-50 text-gray-500 cursor-not-allowed"
                    />
                    {selectedVillageId && !formData.chef_village && (
                      <p className="mt-1 text-xs text-amber-600">
                        Non renseigné pour ce village
                      </p>
                    )}
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">
  Arrêté préfectoral
  <span className="ml-1 text-xs font-normal text-gray-500">(érection du village)</span>
</label>
                    <input
                      type="text"
                      value={formData.arrete_prefectoral ?? ""}
                      readOnly
                      placeholder="Rempli depuis le village sélectionné"
                      className="w-full px-3 py-2 border border-gray-300 rounded-md bg-gray-50 text-gray-500 cursor-not-allowed"
                    />
                  </div>
                </div>
                <div className="mt-4">
                  <label className="block text-sm font-medium text-gray-700 mb-1">Date arrêté (JJ/MM/AAAA)</label>
                  <input
                    type="text"
                    value={formData.arrete_date ?? ""}
                    readOnly
                    placeholder="Rempli depuis le village sélectionné"
                    className="w-full px-3 py-2 border border-gray-300 rounded-md bg-gray-50 text-gray-500 cursor-not-allowed"
                  />
                </div>
              </div>

              {/* Sale */}
              <div className="mt-6">
                <h4 className="font-medium text-gray-700 mb-2">Cession</h4>
                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Statut</label>
                    <select
                      value={formData.statut ?? "actif"}
                      onChange={(e) => handleChange("statut", e.target.value as any)}
                      className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                    >
                      <option value="actif">Actif</option>
                      <option value="vendu">Vendu</option>
                      <option value="litige">Litige</option>
                      <option value="reserve">Réserve</option>
                      <option value="annule">Annulé</option>
                    </select>
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Date de cession (JJ/MM/AAAA)</label>
                    <input
                      type="text"
                      value={formData.date_cession ?? ""}
                      onChange={(e) => handleChange("date_cession", e.target.value)}
                      className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                      placeholder="Ex: 15/08/2024"
                    />
                  </div>
                </div>
                <div className="mt-4">
                  <label className="block text-sm font-medium text-gray-700 mb-1">Prix de cession (FCFA)</label>
                  <input
                    type="text"
                    value={formData.prix_cession ?? ""}
                    onChange={(e) => handleChange("prix_cession", e.target.value.replace(",", "."))}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                    placeholder="Ex: 5000000"
                  />
                </div>
              </div>

              {/* GPS */}
              <div className="mt-6">
                <h4 className="font-medium text-gray-700 mb-2">Coordonnées GPS</h4>
                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Latitude</label>
                    <input
                      type="text"
                      value={formData.latitude ?? ""}
                      onChange={(e) => handleChange("latitude", e.target.value)}
                      className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                      placeholder="Ex: 5.3456"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Longitude</label>
                    <input
                      type="text"
                      value={formData.longitude ?? ""}
                      onChange={(e) => handleChange("longitude", e.target.value)}
                      className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                      placeholder="Ex: -4.2345"
                    />
                  </div>
                </div>
                <div className="mt-4 grid grid-cols-2 gap-4">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Précision GPS (m)</label>
                    <input
                      type="text"
                      value={formData.gps_precision ?? ""}
                      onChange={(e) => handleChange("gps_precision", e.target.value)}
                      className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                      placeholder="Ex: 5"
                    />
                  </div>
                </div>
              </div>

              {/* Miscellaneous */}
              <div className="mt-6">
                <h4 className="font-medium text-gray-700 mb-2">Informations diverses</h4>
                <div>
  <label className="block text-sm font-medium text-gray-700 mb-1">
    Code barre <span className="text-xs text-gray-500">(auto-généré)</span>
  </label>
  <input
    type="text"
    value={formData.code_barre ?? ""}
    readOnly
    disabled
    placeholder="Généré automatiquement"
    className="w-full px-3 py-2 border border-gray-200 rounded-md bg-gray-50 text-gray-500 cursor-not-allowed"
  />
  <p className="mt-1 text-xs text-gray-500">
    Identifiant unique généré à la création, non modifiable
  </p>
</div>
                <div className="mt-4">
                  <label className="block text-sm font-medium text-gray-700 mb-1">Notes</label>
                  <textarea
                    value={formData.notes ?? ""}
                    onChange={(e) => handleChange("notes", e.target.value)}
                    maxLength={1000}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500 h-20"
                    placeholder="Observations complémentaires..."
                  />
                </div>
              </div>
            </div>

            <div className="pt-4 border-t border-gray-200">
              <button
                type="submit"
                disabled={
                  loading ||
                  isLoading ||
                  (villages.length > 0 && !selectedIlotId)
                }
                className="w-full px-4 py-2 bg-blue-600 text-white text-sm rounded-lg hover:bg-blue-700 disabled:opacity-50 transition-colors"
              >
                {loading ? "Enregistrement..." : "Enregistrer le lot"}
              </button>
            </div>
          </form>
        </div>
      </div>
      {selectedLotissementId && (
        <IlotFormModal
          isOpen={ilotModalOpen}
          lotissementId={selectedLotissementId}
          lotissementNom={lotissements.find((l) => l.id === selectedLotissementId)?.nom}
          onClose={() => setIlotModalOpen(false)}
          onSuccess={async (newIlotId) => {
            // Publier événement ilot créé vers le contexte (pour les autres formulaires)
            publishEvent("ilot:created", newIlotId);
            setIlotModalOpen(false);
            setSelectedIlotId(newIlotId);
          }}
        />
      )}
    </div>
  );
};
