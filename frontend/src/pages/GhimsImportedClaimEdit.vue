<template>
<component
  :is="embedded ? 'div' : QPage"
  class="hms-page claim-edit-page"
  :class="{
    'revert-bar-visible': !loading && (status === 'finalized' || status === 'merged'),
    'claim-edit-page--embedded': embedded,
  }"
>
    <HmsPageHeader :title="(status === 'finalized' || status === 'merged') ? 'View imported claim' : 'Edit imported claim'">
      <template #actions>
        <div v-if="claimNav.hasNav" class="row items-center no-wrap q-gutter-xs claim-nav-controls">
          <q-btn
            outline
            color="primary"
            icon="chevron_left"
            label="Previous"
            dense
            :disable="!claimNav.prevId || loading"
            @click="goToAdjacentClaim(claimNav.prevId)"
          />
          <span class="text-body2 text-grey-8 text-weight-medium q-px-sm claim-nav-position">
            {{ claimNav.position }} of {{ claimNav.total }}
          </span>
          <q-btn
            outline
            color="primary"
            icon-right="chevron_right"
            label="Next"
            dense
            :disable="!claimNav.nextId || loading"
            @click="goToAdjacentClaim(claimNav.nextId)"
          />
        </div>

        <HmsButton variant="ghost" size="sm" @click="goBackFromClaim">{{ embedded ? 'Close' : 'Back' }}</HmsButton>

</template>
    </HmsPageHeader>

    <div v-if="!loading" class="claim-hero">
      <div class="claim-hero__main">
        <div class="claim-hero__avatar" aria-hidden="true">{{ ghimsInitials }}</div>
        <div>
          <h2 class="claim-hero__name">{{ ghimsDisplayName }}</h2>
          <div class="claim-hero__meta">
            <span class="mono">{{ payload.claimID || `Item #${itemId}` }}</span>
            <span v-if="payload.hospitalRecNo">Rec {{ payload.hospitalRecNo }}</span>
            <span v-if="payload.memberNo" class="mono">{{ payload.memberNo }}</span>
            <span v-if="payload.claimCheckCode" class="mono">CCC {{ payload.claimCheckCode }}</span>
            <span v-if="clientAgeLabel" class="claim-hero__age">Age {{ clientAgeLabel }}</span>
          </div>
        </div>
      </div>
      <div class="claim-hero__aside">
        <div class="claim-hero__badges">
          <q-badge
            :color="status === 'finalized' ? 'positive' : (status === 'flagged' ? 'negative' : (status === 'vetted' ? 'deep-purple' : (status === 'pharmacy_vetted' ? 'teal' : (status === 'doctor_vetted' ? 'indigo' : 'warning'))))"
            :label="status === 'claims_vetted' ? 'claims vetted' : (status === 'vetted' ? 'pharmacy + doctor vetted' : (status === 'pharmacy_vetted' ? 'pharmacy vetted' : (status === 'doctor_vetted' ? 'doctor vetted' : status)))"
          />
          <q-badge v-if="vetting.pharmacy_vetted" color="teal" label="Pharmacy" />
          <q-badge v-if="vetting.doctor_vetted" color="indigo" label="Doctor" />
          <q-badge
            v-if="ownership.assigned_to_name"
            color="blue-grey"
            :label="ownership.assignment_note ? `Owner: ${ownership.assigned_to_name} (${ownership.assignment_note})` : `Owner: ${ownership.assigned_to_name}`"
          />
          <q-badge v-else color="grey-5" text-color="grey-9" label="Unassigned" />
        </div>
        <div
          v-if="vetting.pharmacy_vetted_by_name || vetting.doctor_vetted_by_name"
          class="text-caption text-grey-7 q-mt-xs"
        >
          <span v-if="vetting.pharmacy_vetted_by_name">Pharmacy vetted by {{ vetting.pharmacy_vetted_by_name }}</span>
          <span v-if="vetting.pharmacy_vetted_by_name && vetting.doctor_vetted_by_name"> · </span>
          <span v-if="vetting.doctor_vetted_by_name">Doctor vetted by {{ vetting.doctor_vetted_by_name }}</span>
        </div>

        <div class="claim-hero__actions q-mt-sm">
          <HmsButton
            variant="primary"
            size="sm"
            :loading="ghimsCompareLoading"
            :disable="loading || !payload.claimID"
            @click="openGhimsLiveCompare"
          >Compare with GHIMS</HmsButton>
        </div>
      </div>
    </div>

    <q-card v-if="loading" flat bordered class="q-pa-md">
      <q-inner-loading showing color="primary" />
    </q-card>

    <q-banner
      v-if="!loading && status === 'merged'"
      class="bg-amber-2 q-mb-md"
      rounded
    >
      <template #avatar>
        <q-icon name="lock_open" color="amber-9" />
      </template>
      <strong>This claim was merged into {{ mergedIntoClaimClaimId || 'another claim' }}</strong>
      <div class="text-caption q-mt-xs">
        It is read-only. Click <strong>Revert merge</strong> to edit again.
      </div>
      <template #action>
        <q-btn
          flat
          color="primary"
          label="Revert merge"
          :loading="reverting"
          @click="revertMerge"
        />
      </template>
    </q-banner>

    <q-banner
      v-else-if="!loading && status === 'finalized'"
      class="bg-amber-2 q-mb-md"
      rounded
    >
      <template #avatar>
        <q-icon name="lock_open" color="amber-9" />
      </template>
      <strong>Imported claim is finalized</strong>
      <div class="text-caption q-mt-xs">
        To make changes, click <strong>Revert to draft</strong> below. Then edit and use <strong>Save and Finalize</strong> when done.
      </div>
      <template #action>
        <q-btn
          flat
          color="primary"
          label="Revert to draft"
          :loading="reverting"
          @click="revertToDraft"
        />
      </template>
    </q-banner>

    <q-card v-if="!loading" flat bordered class="q-mb-md claim-audit-card">
      <q-expansion-item
        default-opened
        icon="history"
        :label="auditActors.length ? `Vetting audit trail (${auditEvents.length})` : 'Vetting audit trail'"
        caption="Who touched this claim and exactly what they changed"
      >
        <q-card-section v-if="auditActors.length" class="q-pt-none">
          <div class="text-caption text-grey-7 q-mb-xs">People who worked on this claim</div>
          <div class="row q-gutter-xs">
            <q-chip
              v-for="actor in auditActors"
              :key="actor.user_id || actor.username"
              dense
              color="blue-grey-1"
              text-color="blue-grey-9"
              icon="person"
            >
              {{ actor.full_name || actor.username }}
              <span v-if="actor.role" class="text-grey-7"> · {{ actor.role }}</span>
            </q-chip>
          </div>
        </q-card-section>
        <q-inner-loading :showing="auditLoading" color="primary" />
        <q-card-section v-if="!auditLoading && !auditEvents.length" class="text-grey-7">
          No vetting actions recorded on this claim yet. Saves, pharmacy/doctor vets, flags, merges, and AI corrections will appear here.
        </q-card-section>
        <q-timeline v-else-if="auditEvents.length" color="primary" class="q-px-md q-pb-md">
          <q-timeline-entry
            v-for="ev in auditEventsNewestFirst"
            :key="ev.id"
            :title="ev.action_label || ev.action"
            :subtitle="auditWhen(ev.created_at)"
            :icon="auditIcon(ev.action)"
            :color="auditColor(ev.action)"
          >
            <div class="text-body2">
              <strong>{{ ev.full_name || ev.username || 'System' }}</strong>
              <span v-if="ev.role" class="text-grey-7"> ({{ ev.role }})</span>
            </div>
            <div v-if="ev.summary" class="text-caption text-grey-8 q-mt-xs">{{ ev.summary }}</div>
            <ul v-if="ev.changes && ev.changes.length" class="claim-audit-changes q-mt-sm q-mb-none">
              <li v-for="(ch, idx) in ev.changes" :key="idx">
                <template v-if="ch.kind === 'added'">
                  Added {{ ch.item_label || ch.field_label }}: <strong>{{ ch.new }}</strong>
                </template>
                <template v-else-if="ch.kind === 'removed'">
                  Removed {{ ch.item_label || ch.field_label }}
                </template>
                <template v-else>
                  <span v-if="ch.item_label">{{ ch.item_label }} — </span>
                  {{ ch.field_label || ch.field }}:
                  <span class="claim-audit-old">{{ ch.old }}</span>
                  →
                  <span class="claim-audit-new">{{ ch.new }}</span>
                </template>
              </li>
            </ul>
            <div v-if="ev.details && ev.details.comment" class="text-caption q-mt-xs">
              Flag: {{ ev.details.comment }}
            </div>
            <div v-if="ev.details && (ev.details.to_user_name || ev.details.from_user_name)" class="text-caption q-mt-xs">
              {{ ev.details.category === 'pharmacy' ? 'Pharmacy owner' : 'Doctor owner' }}:
              {{ ev.details.from_user_name || 'unassigned' }} → {{ ev.details.to_user_name || 'unassigned' }}
            </div>
          </q-timeline-entry>
        </q-timeline>
      </q-expansion-item>
    </q-card>

    <q-form
      v-if="!loading"
      @submit.prevent="saveAndFinalize"
      class="q-gutter-md"
      :inert="(status === 'finalized' || status === 'merged') || undefined"
    >
      <q-banner v-if="claimitErrors.by_section?.other?.length" class="bg-orange-1 q-mb-md" rounded dense>
        <template #avatar><q-icon name="warning" color="orange" /></template>
        <div class="text-subtitle2">ClaimIT reported (fix in the section below if applicable):</div>
        <ul class="q-mt-xs q-mb-none q-pl-md">
          <li v-for="(msg, i) in claimitErrors.by_section.other" :key="i" class="text-body2">{{ msg }}</li>
        </ul>
      </q-banner>

      <q-banner
        v-if="status === 'flagged' && flagComment"
        class="bg-grey-2 q-mb-md"
        rounded
        dense
      >
        <template #avatar><q-icon name="comment" color="dark" /></template>
        <div class="text-subtitle2">Flag reason</div>
        <div class="text-body2">{{ flagComment }}</div>
      </q-banner>

      <AiClaimVettingPanel
        :item-id="itemId"
        :disabled="status === 'finalized' || status === 'merged'"
        :auto-run="false"
        class="q-mb-md"
        @payload-updated="onAiPayloadUpdated"
      />

      <q-card flat bordered>
        <q-card-section>
          <div class="text-h6 q-mb-md">Provider / Claim Header</div>
          <q-banner v-if="claimitErrors.by_section?.provider?.length" class="bg-orange-1 q-mb-md" rounded dense>
            <template #avatar><q-icon name="warning" color="orange" /></template>
            <div class="text-subtitle2">ClaimIT reported:</div>
            <ul class="q-mt-xs q-mb-none q-pl-md">
              <li v-for="(msg, i) in claimitErrors.by_section.provider" :key="i" class="text-body2">{{ msg }}</li>
            </ul>
          </q-banner>
          <div class="row q-col-gutter-md">
            <q-input v-model="payload.claimID" label="Claim ID" filled class="col-12 col-md-3" />
            <q-input v-model="payload.claimCheckCode" label="Claim Check Code" filled class="col-12 col-md-3" />
            <div class="col-12 col-md-6 row items-center q-gutter-sm">
              <q-btn
                color="secondary"
                icon="cloud_download"
                label="Get CCC"
                :loading="fetchingClaimCcc"
                :disable="status === 'finalized' || status === 'merged' || !canGetGhimsCcc || loading"
                @click="onGetGhimsClaimCcc"
              >
                <q-tooltip v-if="!canGetGhimsCcc">
                  Enter a member number to fetch CCC from NHIA
                </q-tooltip>
              </q-btn>
              <span class="text-caption text-grey-7">
                Preview only until Save and Finalize — refresh the page to undo.
              </span>
            </div>
            <q-input v-model="payload.preAuthorizationCodes" label="Pre-Authorization Codes" filled class="col-12 col-md-3" />
            <q-input v-model="payload.physicianID" label="Physician ID" filled class="col-12 col-md-3" />
          </div>
        </q-card-section>
      </q-card>

      <q-card flat bordered>
        <q-card-section>
          <div class="text-h6 q-mb-md">Client Information</div>
          <q-banner v-if="claimitErrors.by_section?.client?.length" class="bg-orange-1 q-mb-md" rounded dense>
            <template #avatar><q-icon name="warning" color="orange" /></template>
            <div class="text-subtitle2">ClaimIT reported:</div>
            <ul class="q-mt-xs q-mb-none q-pl-md">
              <li v-for="(msg, i) in claimitErrors.by_section.client" :key="i" class="text-body2">{{ msg }}</li>
            </ul>
          </q-banner>
          <div class="row q-col-gutter-md">
            <div class="col-12 col-md-3">
              <q-input v-model="payload.memberNo" label="Member No" filled>
                <template v-if="showConvertToHin" v-slot:append>
                  <q-btn
                    flat
                    dense
                    color="primary"
                    label="To HIN"
                    :loading="convertingGhanaCard"
                    :disable="status === 'finalized' || status === 'merged'"
                    @click="onConvertGhanaCardToHin"
                  >
                    <q-tooltip>ClaimIT rejects Ghana Cards — convert to HIN (keeps Ghana Card below)</q-tooltip>
                  </q-btn>
                </template>
              </q-input>
              <div v-if="isMemberNoGhanaCard" class="text-caption text-orange-8 q-mt-xs">
                Ghana Card detected — ClaimIT needs HIN or NHIA number
              </div>
            </div>
            <q-input
              v-if="payload.ghanaCard || showConvertToHin"
              v-model="payload.ghanaCard"
              label="Ghana Card"
              filled
              class="col-12 col-md-3"
              hint="Saved when converting Member No to HIN (used for Get CCC)"
            />
            <q-input v-model="payload.cardSerialNo" label="Card Serial No" filled class="col-12 col-md-3" />
            <q-input v-model="payload.hospitalRecNo" label="Hospital Record No" filled class="col-12 col-md-3" />
            <q-input v-model="payload.gender" label="Gender" filled class="col-12 col-md-3" />
            <q-input v-model="payload.surname" label="Surname" filled class="col-12 col-md-4" />
            <q-input v-model="payload.otherNames" label="Other Names" filled class="col-12 col-md-4" />
            <q-input v-model="payload.dateOfBirth" label="Date of Birth" type="date" filled class="col-12 col-md-4" />
            <q-input
              :model-value="clientAgeLabel || ''"
              label="Age"
              filled
              readonly
              class="col-12 col-md-4"
              hint="Calculated from date of birth — not part of the XML"
            />
          </div>
        </q-card-section>
      </q-card>

      <q-card v-if="!loading" flat bordered class="q-mb-md">
        <q-card-section>
          <div class="text-h6 q-mb-sm">
            Other visits this month ({{ relatedGhimsItems.length }})
          </div>
          <div class="text-caption text-grey-7 q-mb-sm">
            Same source only — XML imports stay with XML, GHIMS monthly stays with monthly.
            Use Compare to check the live GHIMS record.
          </div>
          <div v-if="relatedGhimsItemsLoading" class="text-caption text-grey-7">Loading related claims…</div>
          <q-list
            v-else-if="relatedGhimsItems.length"
            bordered
            separator
            class="rounded-borders"
          >
            <q-item v-for="it in relatedGhimsItems" :key="it.id">
              <q-item-section>
                <q-item-label class="mono">{{ it.claim_claim_id }}</q-item-label>
                <q-item-label caption>
                  {{ it.attendance_type || '—' }} · {{ it.specialty || '—' }}
                  · Dates: {{ (it.dateOfService || []).join(', ') || '—' }}
                  <span v-if="it.principal_gdrg"> · Principal {{ it.principal_gdrg }}</span>
                  <span v-if="it.specialty_mismatch" class="text-orange-8"> · Specialty differs</span>
                </q-item-label>
                <q-item-label caption class="text-grey-7">
                  {{ it.investigations_count }} inv · {{ it.medicines_count }} meds · {{ it.procedures_count }} procs · {{ it.diagnoses_count }} dx
                </q-item-label>
              </q-item-section>
              <q-item-section side class="row q-gutter-xs">
                <q-btn
                  flat
                  size="sm"
                  color="primary"
                  label="View"
                  @click="goToGhimsItem(it.id)"
                />
                <q-btn
                  flat
                  size="sm"
                  color="secondary"
                  label="Merge into this claim"
                  :disable="isLocked || it.status === 'finalized'"
                  @click="openGhimsMergeWizard(it)"
                />
              </q-item-section>
            </q-item>
          </q-list>
          <div v-else class="text-caption text-grey-7">
            No other visits found for this member in the same month.
          </div>
        </q-card-section>
      </q-card>

      <q-card flat bordered>
        <q-card-section>
          <div class="text-h6 q-mb-md">Services</div>
          <q-banner v-if="claimitErrors.by_section?.services?.length" class="bg-orange-1 q-mb-md" rounded dense>
            <template #avatar><q-icon name="warning" color="orange" /></template>
            <div class="text-subtitle2">ClaimIT reported:</div>
            <ul class="q-mt-xs q-mb-none q-pl-md">
              <li v-for="(msg, i) in claimitErrors.by_section.services" :key="i" class="text-body2">{{ msg }}</li>
            </ul>
          </q-banner>
          <div class="row q-col-gutter-md q-mb-md">
            <q-select
              v-model="payload.typeOfService"
              :options="serviceTypeOptions"
              emit-value
              map-options
              filled
              label="Type of Service"
              class="col-12 col-md-3"
            />
            <q-select
              v-model="payload.typeOfAttendance"
              :options="attendanceTypeOptions"
              emit-value
              map-options
              filled
              label="Type of Attendance"
              class="col-12 col-md-3"
            />
            <q-select
              v-model="payload.specialtyAttended"
              :options="specialtyAttendedOptions"
              emit-value
              map-options
              filled
              label="Specialty Attended"
              class="col-12 col-md-3"
              hint="Defaults from principal GDRG; change if needed"
            />
            <q-input v-model="payload.serviceOutcome" label="Service Outcome" filled class="col-12 col-md-3" />
            <q-input v-model="payload.principalGDRG" label="Principal GDRG" filled class="col-12 col-md-3" />
            <q-input v-model="payload.isDependant" label="Is Dependant (0/1)" filled class="col-12 col-md-3" />
            <q-input v-model="payload.isUnbundled" label="Is Unbundled (0/1)" filled class="col-12 col-md-3" />
            <q-input v-model="payload.includesPharmacy" label="Includes Pharmacy (0/1)" filled class="col-12 col-md-3" />
          </div>
          <div class="text-subtitle1 q-mb-sm">Date(s) of Service</div>
          <div v-for="(dt, i) in payload.dateOfService" :key="`date-${i}`" class="row q-col-gutter-sm q-mb-sm">
            <q-input v-model="payload.dateOfService[i]" type="date" filled dense class="col-12 col-md-4" />
            <q-btn
              v-if="status !== 'finalized' && status !== 'merged'"
              flat
              dense
              color="negative"
              icon="delete"
              @click="payload.dateOfService.splice(i, 1)"
            />
          </div>
          <q-btn
            v-if="status !== 'finalized' && status !== 'merged'"
            flat
            color="primary"
            icon="add"
            label="Add Service Date"
            @click="payload.dateOfService.push('')"
          />
        </q-card-section>
      </q-card>

      <q-card flat bordered>
        <q-card-section>
          <div class="row items-center q-mb-sm">
            <div class="text-h6">Diagnosis(es)</div>
            <q-space />
            <q-btn
              v-if="status !== 'finalized' && status !== 'merged' && principalDiagnosisIndex >= 0"
              flat
              dense
              color="primary"
              icon="playlist_add"
              label="Apply template"
              :loading="loadingTemplates"
              @click="openApplyTemplate"
            >
              <q-tooltip>Fill investigations &amp; medicines from a saved diagnosis template</q-tooltip>
            </q-btn>
            <q-btn
              v-if="status !== 'finalized' && status !== 'merged' && principalDiagnosisIndex >= 0"
              flat
              dense
              color="secondary"
              icon="save"
              label="Save as template"
              class="q-ml-xs"
              @click="openSaveTemplate"
            >
              <q-tooltip>Save current investigations &amp; medicines for this principal diagnosis</q-tooltip>
            </q-btn>
          </div>
          <q-banner v-if="claimitErrors.by_section?.diagnosis?.length" class="bg-orange-1 q-mb-md" rounded dense>
            <template #avatar><q-icon name="warning" color="orange" /></template>
            <div class="text-subtitle2">ClaimIT reported:</div>
            <ul class="q-mt-xs q-mb-none q-pl-md">
              <li v-for="(msg, i) in claimitErrors.by_section.diagnosis" :key="i" class="text-body2">{{ msg }}</li>
            </ul>
          </q-banner>
          <div v-for="(d, i) in payload.diagnoses" :key="`diag-${i}`" class="row q-col-gutter-sm q-mb-sm">
            <div class="col-12 text-caption text-grey-7 text-weight-medium">Diagnosis Section {{ i + 1 }}</div>
            <q-select
              :model-value="d._selectedOption || d.icd10"
              :options="diagnosisSearchOptions"
              option-label="optionLabel"
              use-input
              input-debounce="250"
              fill-input
              hide-selected
              clearable
              dense
              filled
              label="Diagnosis (search by code/name)"
              class="col-12 col-md-6"
              @filter="filterDiagnosisSearch"
              @update:model-value="(val) => onDiagnosisSelect(i, val)"
            />
            <q-input v-model="d._diagnosisName" label="Diagnosis Name" filled dense class="col-12 col-md-6" />
            <q-select
              :model-value="d.gdrgCode"
              :options="gdrgSelectOptions(d)"
              option-value="value"
              option-label="value"
              emit-value
              map-options
              use-input
              input-debounce="200"
              clearable
              filled
              dense
              label="GDRG"
              :hint="gdrgFieldHint(d)"
              class="col-12 col-md-4"
              @input-value="(val) => { d._gdrgInput = val }"
              @filter="(val, update, abort) => filterDiagnosisGdrg(i, val, update, abort)"
              @update:model-value="(val) => onDiagnosisGdrgPicked(i, val)"
            >
              <template #option="scope">
                <q-item v-bind="scope.itemProps" dense class="gdrg-option">
                  <q-item-section>
                    <q-item-label class="gdrg-option-code">{{ scope.opt.value }}</q-item-label>
                    <q-item-label v-if="(scope.opt.descriptions || []).length" caption class="gdrg-option-names">
                      <span v-for="(name, n) in scope.opt.descriptions" :key="`${scope.opt.value}-${n}`">{{ name }}</span>
                    </q-item-label>
                  </q-item-section>
                </q-item>
              </template>
              <template #no-option>
                <q-item>
                  <q-item-section class="text-grey">
                    No insurance DRG starts with that. Keep typing another code.
                  </q-item-section>
                </q-item>
              </template>
            </q-select>
            <q-checkbox
              :model-value="principalDiagnosisIndex === i"
              label="Principal diagnosis"
              dense
              class="col-12 col-md-3"
              @update:model-value="(checked) => setPrincipalDiagnosis(i, checked)"
            />
            <q-input v-model="d.icd10" label="ICD10" filled dense class="col-12 col-md-2" />
            <q-input v-model="d.diagnosis" label="Diagnosis" filled dense class="col-12 col-md-7" />
            <q-btn
              v-if="status !== 'finalized' && status !== 'merged'"
              flat
              dense
              color="negative"
              icon="delete"
              @click="removeDiagnosis(i)"
            />
          </div>
          <q-btn
            v-if="status !== 'finalized' && status !== 'merged'"
            flat
            color="primary"
            icon="add"
            label="Add Diagnosis"
            @click="payload.diagnoses.push({ icd10:'', gdrgCode:'', diagnosis:'' })"
          />
        </q-card-section>
      </q-card>

      <q-card flat bordered>
        <q-card-section>
          <div class="text-h6 q-mb-sm">Investigations</div>
          <q-banner v-if="claimitErrors.by_section?.investigations?.length" class="bg-orange-1 q-mb-md" rounded dense>
            <template #avatar><q-icon name="warning" color="orange" /></template>
            <div class="text-subtitle2">ClaimIT reported:</div>
            <ul class="q-mt-xs q-mb-none q-pl-md">
              <li v-for="(msg, i) in claimitErrors.by_section.investigations" :key="i" class="text-body2">{{ msg }}</li>
            </ul>
          </q-banner>
          <div
            v-for="(inv, i) in payload.investigations"
            :key="`inv-${i}`"
            class="row q-col-gutter-sm q-mb-sm"
            :class="claimLineSectionClass(inv) || undefined"
          >
            <div v-if="isOutsideServiceSpan(inv)" class="col-12">
              <q-chip
                dense
                size="sm"
                color="amber-2"
                text-color="amber-10"
                icon="event_busy"
                label="Outside service span (after Get CCC)"
              />
            </div>
            <q-input v-model="inv.serviceDate" type="date" label="Date" filled dense class="col-12 col-md-4" />
            <q-select
              :model-value="inv._selectedOption || inv.gdrgCode"
              :options="investigationSearchOptions"
              option-label="optionLabel"
              use-input
              input-debounce="250"
              fill-input
              hide-selected
              clearable
              dense
              filled
              label="Investigation (search by name/code)"
              class="col-12 col-md-7"
              @filter="filterInvestigationSearch"
              @update:model-value="(val) => onInvestigationSelect(i, val)"
            />
            <q-input v-model="inv._serviceName" label="Service Name" filled dense class="col-12 col-md-7" />
            <q-input v-model="inv.gdrgCode" label="GDRG Code" filled dense class="col-12 col-md-4" />
            <q-btn
              v-if="status !== 'finalized' && status !== 'merged'"
              flat
              dense
              color="negative"
              icon="delete"
              @click="payload.investigations.splice(i,1)"
            />
          </div>
          <q-btn
            v-if="status !== 'finalized' && status !== 'merged'"
            flat
            color="primary"
            icon="add"
            label="Add Investigation"
            @click="addInvestigationRow"
          />
        </q-card-section>
      </q-card>

      <q-card flat bordered>
        <q-card-section>
          <div class="text-h6 q-mb-sm">Medicines</div>
          <q-banner v-if="claimitErrors.by_section?.medicines?.length" class="bg-orange-1 q-mb-md" rounded dense>
            <template #avatar><q-icon name="warning" color="orange" /></template>
            <div class="text-subtitle2">ClaimIT reported:</div>
            <ul class="q-mt-xs q-mb-none q-pl-md">
              <li v-for="(msg, i) in claimitErrors.by_section.medicines" :key="i" class="text-body2">{{ msg }}</li>
            </ul>
          </q-banner>
          <div
            v-for="(m, i) in payload.medicines"
            :key="`med-${i}`"
            class="row q-col-gutter-sm q-mb-sm medicine-section-row"
            :class="[claimLineSectionClass(m), isTrickyMedicine(m) ? 'medicine-tricky-prescription-section' : ''].filter(Boolean)"
          >
            <div class="col-12 row items-center q-gutter-xs">
              <div class="text-caption text-grey-7 text-weight-medium">Medicine Section {{ i + 1 }}</div>
              <q-chip
                v-if="isMedicineNotCovered(m)"
                dense
                size="sm"
                color="red-2"
                text-color="negative"
                icon="warning"
                label="Not covered by insurance"
              />
              <q-chip
                v-else-if="isOutsideServiceSpan(m)"
                dense
                size="sm"
                color="amber-2"
                text-color="amber-10"
                icon="event_busy"
                label="Outside service span (after Get CCC)"
              />
              <q-chip
                v-if="isTrickyMedicine(m)"
                dense
                size="sm"
                color="amber-2"
                text-color="amber-10"
                icon="info"
                label="Exception prescription — ClaimIT reads Unparsed"
              />
            </div>
            <q-select
              :model-value="m._selectedOption || m.medicineCode"
              :options="medicineSearchOptions"
              option-label="optionLabel"
              use-input
              input-debounce="250"
              fill-input
              hide-selected
              clearable
              dense
              filled
              label="Medicine (search by name/code)"
              class="col-12 col-md-4"
              @filter="filterMedicineSearch"
              @update:model-value="(val) => onMedicineSelect(i, val)"
            />
            <q-input v-model="m._serviceName" label="Medicine Name" filled dense class="col-12 col-md-4" />
            <q-input v-model="m.medicineCode" label="Medicine Code" filled dense class="col-12 col-md-2" />
            <q-input v-model="m.dispensedQty" label="Qty" filled dense class="col-12 col-md-1" />
            <q-input v-model="m.serviceDate" type="date" label="Date" filled dense class="col-12 col-md-2" />
            <q-input
              v-model="m.prescription.dose"
              label="Dose"
              filled
              dense
              class="col-12 col-md-2"
              :hint="isTrickyMedicine(m) ? 'Leave blank if the schedule is tricky' : 'Check field'"
              @update:model-value="() => syncPrescriptionUnparsed(m)"
            />
            <q-input
              v-model="m.prescription.frequency"
              label="Frequency"
              filled
              dense
              class="col-12 col-md-2"
              :hint="isTrickyMedicine(m) ? 'Leave blank if the schedule is tricky' : 'Check field'"
              @update:model-value="() => syncPrescriptionUnparsed(m)"
            />
            <q-input
              v-model="m.prescription.duration"
              label="Duration"
              filled
              dense
              class="col-12 col-md-2"
              :hint="isTrickyMedicine(m) ? 'Leave blank if the schedule is tricky' : 'Type number, then space / Tab / leave field for “days”'"
              @update:model-value="() => onDurationInput(m)"
              @blur="() => onDurationCommit(m)"
              @keydown.tab="() => onDurationCommit(m)"
            />
            <q-input
              v-model="m.prescription.unparsed"
              label="Unparsed"
              filled
              dense
              class="col-12 col-md-10"
              hint="ClaimIT reads this free text. Dose does not have to be a number."
              @blur="() => applyUnparsedPrescriptionFields(m)"
            />
            <q-btn
              v-if="status !== 'finalized' && status !== 'merged'"
              flat
              dense
              color="negative"
              icon="delete"
              @click="payload.medicines.splice(i,1)"
            />
          </div>
          <q-btn
            v-if="status !== 'finalized' && status !== 'merged'"
            flat
            color="primary"
            icon="add"
            label="Add Medicine"
            @click="addMedicine"
          />
        </q-card-section>
      </q-card>

      <q-card flat bordered>
        <q-card-section>
          <div class="text-h6 q-mb-sm">Procedures</div>
          <q-banner v-if="claimitErrors.by_section?.procedures?.length" class="bg-orange-1 q-mb-md" rounded dense>
            <template #avatar><q-icon name="warning" color="orange" /></template>
            <div class="text-subtitle2">ClaimIT reported:</div>
            <ul class="q-mt-xs q-mb-none q-pl-md">
              <li v-for="(msg, i) in claimitErrors.by_section.procedures" :key="i" class="text-body2">{{ msg }}</li>
            </ul>
          </q-banner>
          <div
            v-for="(p, i) in payload.procedures"
            :key="`proc-${i}`"
            class="row q-col-gutter-sm q-mb-sm"
            :class="claimLineSectionClass(p) || undefined"
          >
            <div v-if="isOutsideServiceSpan(p)" class="col-12">
              <q-chip
                dense
                size="sm"
                color="amber-2"
                text-color="amber-10"
                icon="event_busy"
                label="Outside service span (after Get CCC)"
              />
            </div>
            <q-input v-model="p.serviceDate" type="date" label="Date" filled dense class="col-12 col-md-2" />
            <q-select
              :model-value="p._selectedOption || p.gdrgCode"
              :options="procedureSearchOptions"
              option-label="optionLabel"
              use-input
              input-debounce="250"
              fill-input
              hide-selected
              clearable
              dense
              filled
              label="Procedure (search by name/code)"
              class="col-12 col-md-5"
              @filter="filterProcedureSearch"
              @update:model-value="(val) => onProcedureSelect(i, val)"
            />
            <q-input v-model="p._serviceName" label="Procedure Name" filled dense class="col-12 col-md-4" />
            <q-checkbox
              v-if="showProcedurePrincipalPicker"
              :model-value="!!p.is_principal"
              label="Principal"
              dense
              class="col-12 col-md-2"
              :disable="!(p.description || p._serviceName || p.gdrgCode)"
              @update:model-value="(checked) => setPrincipalProcedure(i, checked)"
            />
            <q-input
              v-model="p.gdrgCode"
              label="GDRG Code"
              filled
              dense
              class="col-12 col-md-2"
              @blur="onProcedureGdrgChange(i)"
            />
            <q-select
              :model-value="p.diagnosis || p.icd10"
              :options="diagnosisSearchOptions"
              option-label="optionLabel"
              use-input
              input-debounce="250"
              fill-input
              hide-selected
              clearable
              dense
              filled
              label="Diagnosis (search ICD-10)"
              class="col-12 col-md-6"
              @filter="filterDiagnosisSearch"
              @update:model-value="(val) => onProcedureDiagnosisSelect(i, val)"
            />
            <q-input v-model="p.icd10" label="ICD10" filled dense class="col-12 col-md-2" />
            <q-input v-model="p.description" label="Description" filled dense class="col-12 col-md-5" />
            <q-input v-model="p.diagnosis" label="Diagnosis text" filled dense class="col-12 col-md-10" />
            <q-btn
              v-if="status !== 'finalized' && status !== 'merged'"
              flat
              dense
              color="negative"
              icon="delete"
              @click="removeProcedure(i)"
            />
          </div>
          <q-btn
            v-if="status !== 'finalized' && status !== 'merged'"
            flat
            color="primary"
            icon="add"
            label="Add Procedure"
            @click="addProcedureRow"
          />
        </q-card-section>
      </q-card>

      <!-- Client Claim Summary -->
      <q-card flat bordered>
        <q-card-section>
          <div class="text-h6 q-mb-md">Client Claim Summary</div>
          <q-table
            :rows="claimSummary"
            :columns="summaryColumns"
            row-key="type"
            flat
            dense
          >
            <template v-slot:body-cell-tariff_amount="props">
              <q-td :props="props" class="text-right">
                {{ formatCurrency(props.value) }}
              </q-td>
            </template>
          </q-table>
          <div class="text-h6 q-mt-md text-right">
            Total: {{ formatCurrency(totalClaimAmount) }}
          </div>
        </q-card-section>
      </q-card>

      <div class="row q-gutter-md">
        <q-btn
          v-if="status !== 'finalized' && status !== 'merged' && canVetPharmacy"
          :color="vetting.pharmacy_vetted ? 'orange-9' : 'teal-7'"
          text-color="white"
          unelevated
          :icon="vetting.pharmacy_vetted ? 'undo' : 'local_pharmacy'"
          :label="vetting.pharmacy_vetted ? 'Revert pharmacy vet' : 'Vet by Pharmacy'"
          :loading="vettingPharmacy"
          @click="vetByPharmacy"
        >
          <q-tooltip v-if="vetting.pharmacy_vetted_by_name">
            Pharmacy vetted by {{ vetting.pharmacy_vetted_by_name }}
          </q-tooltip>
        </q-btn>
        <q-btn
          v-if="status !== 'finalized' && status !== 'merged' && canVetDoctor"
          :color="vetting.doctor_vetted ? 'orange-9' : 'indigo-7'"
          text-color="white"
          unelevated
          :icon="vetting.doctor_vetted ? 'undo' : 'medical_services'"
          :label="vetting.doctor_vetted ? 'Revert doctor vet' : 'Vet by Doctor'"
          :loading="vettingDoctor"
          @click="vetByDoctor"
        >
          <q-tooltip v-if="vetting.doctor_vetted_by_name">
            Doctor vetted by {{ vetting.doctor_vetted_by_name }}
          </q-tooltip>
        </q-btn>
        <q-btn
          v-if="status !== 'finalized' && status !== 'merged'"
          type="submit"
          color="primary"
          label="Save and Finalize"
          :loading="saving"
        />
        <q-btn
          v-if="status !== 'finalized' && status !== 'merged'"
          color="negative"
          :label="status === 'flagged' ? 'Flagged' : 'Flag claim'"
          :disable="status === 'flagged'"
          outline
          :loading="saving"
          @click="flagClaim"
        />
      </div>
    </q-form>

    <div
      v-if="!loading && (status === 'finalized' || status === 'merged')"
      class="revert-claim-fixed-bar row items-center justify-center q-pa-sm shadow-6"
    >
      <span class="q-mr-md text-weight-medium">
        {{ status === 'merged' ? 'Merged claim is read-only.' : 'Imported claim is finalized.' }}
      </span>
      <q-btn
        color="primary"
        :label="status === 'merged' ? 'Revert merge' : 'Revert to draft'"
        :loading="reverting"
        icon="undo"
        @click="status === 'merged' ? revertMerge() : revertToDraft()"
      />
    </div>

    <!-- Apply diagnosis template -->
    <q-dialog v-model="showApplyTemplateDialog" persistent>
      <q-card style="min-width: 520px; max-width: 720px">
        <q-card-section>
          <div class="text-h6">Apply diagnosis template</div>
          <div class="text-caption text-grey-7">
            Principal: {{ principalDiagnosisLabel }}
          </div>
        </q-card-section>
        <q-card-section v-if="!selectedApplyTemplate">
          <q-banner
            v-if="!templatesHaveExactMatch && (matchedTemplates || []).length"
            dense
            rounded
            class="bg-orange-1 text-orange-10 q-mb-md"
          >
            <template #avatar><q-icon name="info" color="orange" /></template>
            No templates are mapped to this diagnosis. You can still choose any template below and pick its investigations and medicines.
          </q-banner>
          <div v-if="!(matchedTemplates || []).length" class="text-grey-7">
            No templates available. Create one from Claims → Diagnosis Templates, or Save as template from this claim.
          </div>
          <q-list v-else bordered separator>
            <q-item
              v-for="t in matchedTemplates"
              :key="t.id"
              clickable
              v-ripple
              @click="selectApplyTemplate(t)"
            >
              <q-item-section>
                <q-item-label>{{ t.name }}</q-item-label>
                <q-item-label caption>
                  {{ (t.investigations || []).length }} investigations · {{ (t.medicines || []).length }} medicines
                  <span v-if="matchedTemplateIds.has(t.id)" class="text-positive"> · matched</span>
                  <span v-else class="text-orange-8"> · not mapped to this diagnosis</span>
                </q-item-label>
              </q-item-section>
              <q-item-section side>
                <q-icon name="chevron_right" />
              </q-item-section>
            </q-item>
          </q-list>
        </q-card-section>
        <q-card-section v-else>
          <div class="text-subtitle2 q-mb-sm">{{ selectedApplyTemplate.name }} — tick items to apply</div>
          <div class="text-caption text-grey-7 q-mb-sm">
            Ticked medicines are added as new rows, even if that drug is already on the claim. Unticked items are not added.
          </div>
          <div v-if="(applyInvChoices || []).length" class="q-mb-md">
            <div class="text-weight-medium q-mb-xs">Investigations</div>
            <q-input
              v-model="applyTemplateServiceDate"
              type="date"
              filled
              dense
              class="q-mb-sm"
              label="Investigation service date"
              hint="Used for all selected investigations"
            />
            <q-option-group v-model="selectedApplyInvIndexes" :options="applyInvChoices" type="checkbox" color="primary" />
          </div>
          <div v-if="(applyMedChoices || []).length">
            <div class="text-weight-medium q-mb-xs">Medicines</div>
            <div class="text-caption text-grey-7 q-mb-sm">Set a date for each medicine you tick.</div>
            <div
              v-for="opt in applyMedChoices"
              :key="`apply-med-${opt.value}`"
              class="row items-center q-col-gutter-sm q-mb-sm"
            >
              <div class="col-auto">
                <q-checkbox
                  :model-value="selectedApplyMedIndexes.includes(opt.value)"
                  @update:model-value="(v) => toggleApplyMed(opt.value, v)"
                />
              </div>
              <div class="col">
                <div class="text-body2">{{ opt.label }}</div>
              </div>
              <div class="col-12 col-sm-4">
                <q-input
                  v-model="applyMedServiceDates[opt.value]"
                  type="date"
                  filled
                  dense
                  label="Date"
                  :disable="!selectedApplyMedIndexes.includes(opt.value)"
                />
              </div>
            </div>
          </div>
        </q-card-section>
        <q-card-actions align="right">
          <q-btn flat label="Cancel" @click="closeApplyTemplate" />
          <q-btn
            v-if="selectedApplyTemplate"
            flat
            label="Back"
            @click="selectedApplyTemplate = null"
          />
          <q-btn
            v-if="selectedApplyTemplate"
            color="primary"
            label="Apply selected"
            :loading="applyingTemplate"
            @click="confirmApplyTemplate"
          />
        </q-card-actions>
      </q-card>
    </q-dialog>

    <!-- Save diagnosis template from claim -->
    <q-dialog v-model="showSaveTemplateDialog" persistent>
      <q-card style="min-width: 520px; max-width: 720px">
        <q-card-section>
          <div class="text-h6">Save as diagnosis template</div>
          <div class="text-caption text-grey-7">{{ principalDiagnosisLabel }}</div>
        </q-card-section>
        <q-card-section class="q-gutter-md">
          <q-input v-model="saveTemplateForm.name" filled label="Template name *" />
          <q-input v-model="saveTemplateForm.match_keywords" filled dense label="Match keywords" hint="comma-separated; used to find this template later" />
          <div class="text-caption">Tick investigations &amp; medicines to include</div>
          <div v-if="(saveInvChoices || []).length">
            <div class="text-weight-medium q-mb-xs">Investigations</div>
            <q-option-group v-model="selectedSaveInvIndexes" :options="saveInvChoices" type="checkbox" color="primary" />
          </div>
          <div v-if="(saveMedChoices || []).length">
            <div class="text-weight-medium q-mb-xs">Medicines</div>
            <q-option-group v-model="selectedSaveMedIndexes" :options="saveMedChoices" type="checkbox" color="primary" />
          </div>
          <q-toggle v-model="saveTemplateForm.is_shared" label="Share with other claims users" />
        </q-card-section>
        <q-card-actions align="right">
          <q-btn flat label="Cancel" v-close-popup />
          <q-btn color="primary" label="Save template" :loading="savingTemplate" @click="confirmSaveTemplate" />
        </q-card-actions>
      </q-card>
    </q-dialog>

    <!-- Merge wizard dialog -->
    <q-dialog v-model="showGhimsMergeWizard" persistent>
      <q-card style="min-width: 520px; max-width: 680px">
        <q-card-section>
          <div class="text-h6">Merge claim into this one</div>
          <div v-if="ghimsMergeSource" class="text-caption text-grey-7 q-mt-xs">
            Source: {{ ghimsMergeSource.claim_claim_id }} · {{ ghimsMergeSource.specialty || '—' }}
          </div>
        </q-card-section>

        <q-card-section v-if="ghimsMergeSource?.specialty_mismatch">
          <q-banner class="bg-orange-1" rounded dense>
            <template #avatar><q-icon name="warning" color="orange" /></template>
            <strong>Specialties differ</strong> — merging claims with different specialties may cause NHIA rejection.
            The target specialty ({{ payload.specialtyAttended }}) will be kept.
          </q-banner>
        </q-card-section>

        <q-card-section>
          <div class="text-subtitle2 q-mb-sm">Which claim-level service dates should be kept?</div>
          <q-option-group
            v-model="mergeKeepDatesFrom"
            :options="[
              { label: `This claim's dates (${(payload.dateOfService || []).join(', ') || '—'})`, value: 'target' },
              { label: `Source claim's dates (${(ghimsMergeSource?.dateOfService || []).join(', ') || '—'})`, value: 'source' },
            ]"
            type="radio"
            color="primary"
          />
          <div class="text-caption text-grey-7 q-mt-xs">
            Line-item service dates (on each investigation/medicine/procedure) are always preserved from both claims.
          </div>
        </q-card-section>

        <q-card-section v-if="ghimsMergePreview">
          <div class="text-subtitle2 q-mb-sm">Preview — items to be added</div>
          <div v-if="ghimsMergePreview.warnings?.length" class="q-mb-sm">
            <q-banner v-for="(w, i) in ghimsMergePreview.warnings" :key="i" class="bg-orange-1 q-mb-xs" rounded dense>
              <template #avatar><q-icon name="info" color="orange" /></template>
              {{ w }}
            </q-banner>
          </div>
          <div class="text-caption">
            <div v-if="ghimsMergePreview.items_added?.diagnoses">+ {{ ghimsMergePreview.items_added.diagnoses }} diagnosis(es)</div>
            <div v-if="ghimsMergePreview.items_added?.investigations">+ {{ ghimsMergePreview.items_added.investigations }} investigation(s)</div>
            <div v-if="ghimsMergePreview.items_added?.medicines">+ {{ ghimsMergePreview.items_added.medicines }} medicine(s)</div>
            <div v-if="ghimsMergePreview.items_added?.procedures">+ {{ ghimsMergePreview.items_added.procedures }} procedure(s)</div>
            <div v-if="!ghimsMergePreview.items_added?.diagnoses && !ghimsMergePreview.items_added?.investigations && !ghimsMergePreview.items_added?.medicines && !ghimsMergePreview.items_added?.procedures" class="text-grey-7">
              No new items to add (all already present).
            </div>
          </div>
        </q-card-section>

        <q-card-actions align="right">
          <q-btn flat label="Cancel" v-close-popup />
          <q-btn
            v-if="!ghimsMergePreview"
            color="primary"
            label="Preview merge"
            :loading="ghimsMergeLoading"
            @click="loadGhimsMergePreview"
          />
          <q-btn
            v-else
            color="primary"
            label="Confirm merge"
            :loading="ghimsMergeLoading"
            @click="confirmGhimsMerge"
          />
        </q-card-actions>
      </q-card>
    </q-dialog>
  
      
    
    <q-dialog
      v-model="ghimsCompareOpen"
      persistent
      :maximized="ghimsCompareMaximized"
      :seamless="ghimsCompareMinimized"
      class="ghims-compare-dialog"
      @hide="onGhimsCompareHide"
    >
      <q-card
        class="ghims-compare-shell"
        :class="{
          'is-maximized': ghimsCompareMaximized,
          'is-minimized': ghimsCompareMinimized,
        }"
        :style="ghimsCompareShellStyle"
      >
        <header
          class="ghims-compare-head"
          @dblclick="toggleGhimsCompareMaximize"
        >
          <div>
            <div class="ghims-compare-kicker">Government GHIMS</div>
            <div class="ghims-compare-title">Live clinical compare</div>
            <div v-if="!ghimsCompareMinimized" class="ghims-compare-meta">
              <span class="mono">{{ ghimsCompare?.visitation_id || payload.claimID }}</span>
              <span v-if="ghimsCompare?.hospital_rec_no">Rec {{ ghimsCompare.hospital_rec_no }}</span>
              <button
                v-if="ghimsMissingCount"
                type="button"
                class="ghims-chip ghims-chip--warn"
                :class="{ 'ghims-chip--active': ghimsRecordFilter === 'missing' }"
                @click="focusMissingOnClaim"
              >
                {{ ghimsMissingCount }} missing on claim
              </button>
            </div>
          </div>
          <div class="ghims-compare-window-actions">
            <q-btn
              :icon="ghimsCompareMinimized ? 'web_asset' : 'remove'"
              flat
              round
              dense
              :aria-label="ghimsCompareMinimized ? 'Restore compare window' : 'Minimize compare window'"
              @click="toggleGhimsCompareMinimize"
            >
              <q-tooltip>{{ ghimsCompareMinimized ? 'Restore' : 'Minimize' }}</q-tooltip>
            </q-btn>
            <q-btn
              :icon="ghimsCompareMaximized ? 'filter_none' : 'crop_square'"
              flat
              round
              dense
              :disable="ghimsCompareMinimized"
              :aria-label="ghimsCompareMaximized ? 'Restore compare window size' : 'Maximize compare window'"
              @click="toggleGhimsCompareMaximize"
            >
              <q-tooltip>{{ ghimsCompareMaximized ? 'Restore size' : 'Maximize' }}</q-tooltip>
            </q-btn>
            <q-btn icon="close" flat round dense aria-label="Close compare window" v-close-popup>
              <q-tooltip>Close</q-tooltip>
            </q-btn>
          </div>
        </header>

        <q-card-section v-show="!ghimsCompareMinimized" class="ghims-compare-body">
          <q-banner v-if="ghimsCompareError" class="bg-negative text-white q-mb-md" rounded>{{ ghimsCompareError }}</q-banner>
          <div v-else-if="ghimsCompareLoading" class="text-grey-7 q-pa-lg">Loading from GHIMS…</div>

          <div v-else-if="ghimsCompare">
            <div class="ghims-record-picker">
              <div class="ghims-record-picker__label">Select Medical Record</div>
              <q-select
                v-model="ghimsRecordFilter"
                :options="ghimsRecordSelectOptions"
                emit-value
                map-options
                dense
                outlined
                class="ghims-record-picker__select"
              />
              <div class="ghims-record-picker__count">{{ visibleGhimsRecords.length }}</div>
            </div>
            <article
              v-for="rec in visibleGhimsRecords"
              :key="rec.request_id"
              :id="'ghims-rec-' + rec.request_id"
              class="ghims-record"
              :class="{ 'is-missing-record': ghimsHighlightMissing && recHasMissing(rec) }"
            >
              <div class="ghims-record__bar">
                <div>
                  <div class="ghims-record__title">{{ rec.title || 'Clinical record' }}</div>
                  <div class="ghims-record__byline">
                    <span v-if="rec.entered_by">By {{ rec.entered_by }}</span>
                    <span v-if="rec.date">On {{ formatGhimsDate(rec.date) }}</span>
                  </div>
                </div>
              </div>

              <table v-if="(rec.fields || []).some(f => f.value)" class="ghims-table">
                <tbody>
                  <tr v-for="(fld, i) in rec.fields.filter(f => f.label || f.value)" :key="'f'+i">
                    <th>{{ fld.label }}</th>
                    <td>{{ fld.value || '—' }}</td>
                  </tr>
                </tbody>
              </table>

              <div v-if="(rec.prescriptions || []).length" class="ghims-table-wrap">
                <div class="ghims-table-caption">Drug prescription</div>
                <table class="ghims-table ghims-table--grid">
                  <thead>
                    <tr>
                      <th style="width:48px">No.</th>
                      <th>Medical items / consumables</th>
                      <th>Dose</th>
                      <th>Route</th>
                      <th>Frequency</th>
                      <th>Duration</th>
                      <th style="width:110px"></th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="p in rec.prescriptions" :key="p.drug_id + '-' + p.no" :class="ghimsRowClass(p, rec, 'rx')">
                      <td>{{ p.no }}</td>
                      <td>{{ p.name }}</td>
                      <td>{{ p.dose }}</td>
                      <td>{{ p.route }}</td>
                      <td>{{ p.frequency }}</td>
                      <td>{{ p.duration }}</td>
                      <td class="ghims-row-actions">
                        <span v-if="p.state === 'cancelled' || rec.cancelled" class="ghims-pill ghims-pill--cancel">Cancelled</span>
                        <span v-else-if="p.state === 'unavailable'" class="ghims-pill">Unavailable</span>
                        <span v-else-if="claimHasMedicine(p.name)" class="ghims-pill ghims-pill--on">On claim</span>
                        <q-btn
                          v-else
                          dense flat color="primary" label="Add" size="sm"
                          :loading="ghimsAddingKey === ghimsRxKey(rec, p)"
                          @click="addGhimsPrescription(rec, p)"
                        />
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>

              <div v-if="(rec.investigations || []).length" class="ghims-table-wrap">
                <div class="ghims-table-caption">Investigations</div>
                <table class="ghims-table ghims-table--grid">
                  <thead>
                    <tr>
                      <th style="width:48px">No.</th>
                      <th>Investigation</th>
                      <th style="width:110px"></th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="inv in rec.investigations" :key="(inv.lab_test_id || inv.name) + '-' + inv.no" :class="ghimsRowClass(inv, rec, 'inv')">
                      <td>{{ inv.no }}</td>
                      <td>{{ inv.name || inv.label }}</td>
                      <td class="ghims-row-actions">
                        <span v-if="inv.state === 'cancelled' || rec.cancelled" class="ghims-pill ghims-pill--cancel">Cancelled</span>
                        <span v-else-if="claimHasInvestigation(inv.name || inv.label)" class="ghims-pill ghims-pill--on">On claim</span>
                        <q-btn
                          v-else
                          dense flat color="primary" label="Add" size="sm"
                          :loading="ghimsAddingKey === ghimsInvKey(rec, inv)"
                          @click="addGhimsInvestigation(rec, inv)"
                        />
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </article>
            <div v-if="!visibleGhimsRecords.length" class="text-grey-6 q-pa-md">
              {{ ghimsRecords.length ? 'No records match this selection.' : 'No EMR clinical records found for this visit.' }}
            </div>
          </div>

        </q-card-section>

        <template v-if="!ghimsCompareMaximized && !ghimsCompareMinimized">
          <div class="ghims-compare-resize ghims-compare-resize--n" @mousedown.prevent="startGhimsCompareResize('n', $event)" />
          <div class="ghims-compare-resize ghims-compare-resize--s" @mousedown.prevent="startGhimsCompareResize('s', $event)" />
          <div class="ghims-compare-resize ghims-compare-resize--e" @mousedown.prevent="startGhimsCompareResize('e', $event)" />
          <div class="ghims-compare-resize ghims-compare-resize--w" @mousedown.prevent="startGhimsCompareResize('w', $event)" />
          <div class="ghims-compare-resize ghims-compare-resize--ne" @mousedown.prevent="startGhimsCompareResize('ne', $event)" />
          <div class="ghims-compare-resize ghims-compare-resize--nw" @mousedown.prevent="startGhimsCompareResize('nw', $event)" />
          <div class="ghims-compare-resize ghims-compare-resize--se" @mousedown.prevent="startGhimsCompareResize('se', $event)" />
          <div class="ghims-compare-resize ghims-compare-resize--sw" @mousedown.prevent="startGhimsCompareResize('sw', $event)" />
        </template>
      </q-card>
    </q-dialog>

</component>
</template>

<script setup>
import { ref, reactive, computed, watch, nextTick, onBeforeUnmount } from 'vue';
import HmsPageHeader from '../components/ui/HmsPageHeader.vue';
import HmsButton from '../components/ui/HmsButton.vue';
import AiClaimVettingPanel from '../components/claims/AiClaimVettingPanel.vue';
import { useRoute, useRouter } from 'vue-router';
import { QPage, useQuasar } from 'quasar';
import { claimsAPI, priceListAPI } from '../services/api';
import { useAuthStore } from '../stores/auth';
import {
  confirmClaimGetCcc,
  canFetchClaimCcc,
  applyGhimsFetchCccToPayload,
  applyServiceDateChangeToGhimsPayload,
} from '../utils/claimGetCcc';
import { isGhanaCard, memberNoForCcc, normalizeGhanaCard } from '../utils/memberIdentity';
import { formatAgeFromDateOfBirth } from '../utils/dateUtils';
import {
  buildTemplateMatchFromPrincipal,
  investigationFromTemplateItem,
  medicineFromTemplateItem,
  serializeInvestigationForTemplate,
  serializeMedicineForTemplate,
  mergeMatchedAndAllTemplates,
  findExistingClaimItemIndex,
} from '../utils/claimDiagnosisTemplates';
import {
  asMedicineList,
  isMedicineNotCovered,
  isOutsideServiceSpan,
  normalizeInsuranceCovered,
  claimLineSectionClass,
} from '../utils/claimMedicineCoverage';
import { getGhimsNavPosition } from '../utils/claimNav';
import { sortClaimMedicinesByDateAsc } from '../utils/claimMedicineSort';
import {
  hydratePrescription,
  isTrickyMedicine,
  parseUnparsedPrescription,
  prescriptionReadyForFinalize,
} from '../utils/ghimsPrescription';

const props = defineProps({
  embedded: { type: Boolean, default: false },
  embeddedItemId: { type: [Number, String], default: null },
});
const emit = defineEmits(['close', 'finalized', 'item-changed']);

const route = useRoute();
const $router = useRouter();
const $q = useQuasar();
const authStore = useAuthStore();
const loading = ref(true);
const saving = ref(false);
const reverting = ref(false);
const vettingPharmacy = ref(false);
const vettingDoctor = ref(false);
const vetting = reactive({
  pharmacy_vetted: false,
  pharmacy_vetted_at: null,
  pharmacy_vetted_by_name: null,
  doctor_vetted: false,
  doctor_vetted_at: null,
  doctor_vetted_by_name: null,
});
const ownership = reactive({
  assigned_to_id: null,
  assigned_to_name: null,
  assignment_note: null,
});
const canVetPharmacy = computed(() =>
  authStore.canAccess(['Pharmacy', 'Pharmacy Head', 'Claims', 'Admin'])
);
const canVetDoctor = computed(() =>
  authStore.canAccess(['Doctor', 'PA', 'Claims', 'Admin'])
);
const auditLoading = ref(false);
const auditEvents = ref([]);
const auditActors = ref([]);
const auditEventsNewestFirst = computed(() => [...auditEvents.value].reverse());

function auditWhen(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return String(iso);
  return d.toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  });
}

function auditIcon(action) {
  const map = {
    imported: 'download',
    ghims_synced: 'sync',
    updated: 'edit',
    pharmacy_vetted: 'local_pharmacy',
    pharmacy_vet_reverted: 'undo',
    doctor_vetted: 'medical_services',
    doctor_vet_reverted: 'undo',
    finalized: 'lock',
    reopened: 'lock_open',
    flagged: 'flag',
    assigned: 'person_add',
    unassigned: 'person_remove',
    merged: 'call_merge',
    merge_received: 'call_merge',
    merge_reverted: 'undo',
    ai_applied: 'smart_toy',
    ai_vetted: 'smart_toy',
  };
  return map[action] || 'history';
}

function auditColor(action) {
  const map = {
    pharmacy_vetted: 'teal',
    doctor_vetted: 'indigo',
    flagged: 'negative',
    finalized: 'positive',
    updated: 'primary',
    ai_applied: 'purple',
    ai_vetted: 'purple',
    imported: 'blue-grey',
    ghims_synced: 'blue-grey',
  };
  return map[action] || 'grey';
}

async function loadAuditTrail() {
  if (!itemId.value) return;
  auditLoading.value = true;
  try {
    const res = await claimsAPI.getGhimsImportItemAudit(itemId.value);
    auditEvents.value = res.data?.events || [];
    auditActors.value = res.data?.actors || [];
  } catch {
    auditEvents.value = [];
    auditActors.value = [];
  } finally {
    auditLoading.value = false;
  }
}

function applyVettingFromItem(data = {}) {
  if (data.status) status.value = data.status;
  vetting.pharmacy_vetted = !!data.pharmacy_vetted || !!data.pharmacy_vetted_at;
  vetting.pharmacy_vetted_at = data.pharmacy_vetted_at || null;
  vetting.pharmacy_vetted_by_name = data.pharmacy_vetted_by_name || null;
  vetting.doctor_vetted = !!data.doctor_vetted || !!data.doctor_vetted_at;
  vetting.doctor_vetted_at = data.doctor_vetted_at || null;
  vetting.doctor_vetted_by_name = data.doctor_vetted_by_name || null;
  ownership.assigned_to_id = data.assigned_to_id ?? null;
  ownership.assigned_to_name = data.assigned_to_name || null;
  ownership.assignment_note = data.assignment_note || null;
}

async function buildGhimsSavePayload(action = 'saving') {
  reorderDiagnosesWithPrincipalFirst();
  const clean = normalize(payload);
  validateCoveredMedicinesOrThrow(payload.medicines);
  const { missingMedicineDates, missingInvestigationDates, missingProcedureDates } = validateServiceDates(clean);
  if (missingMedicineDates.length) {
    throw new Error(`Medicine section(s) missing service date. Please enter date: medicine section(s): ${missingMedicineDates.join(', ')}`);
  }
  if (missingInvestigationDates.length) {
    throw new Error(`Investigation section(s) missing service date. Please enter date: investigation section(s): ${missingInvestigationDates.join(', ')}`);
  }
  if (missingProcedureDates.length) {
    throw new Error(`Procedure section(s) missing service date. Please enter date: procedure section(s): ${missingProcedureDates.join(', ')}`);
  }
  const invalidDiagnosisSections = validateDiagnosisGdrg(clean.diagnoses || []);
  if (invalidDiagnosisSections.length) {
    throw new Error(`Diagnosis section(s) missing GDRG. Please enter GDRG before saving: ${invalidDiagnosisSections.join(', ')}`);
  }
  assertMedicineFieldsOrThrow(clean.medicines || [], action);
  (payload.medicines || []).forEach((m) => syncPrescriptionUnparsed(m));
  (clean.medicines || []).forEach((m) => applyUnparsedPrescriptionFields(m));
  clean.investigations = (clean.investigations || []).map(({ serviceDate, gdrgCode }) => ({ serviceDate, gdrgCode }));
  clean.procedures = (clean.procedures || []).map(({ serviceDate, gdrgCode, description, icd10, diagnosis }) => ({ serviceDate, gdrgCode, description, icd10, diagnosis }));
  clean.medicines = (clean.medicines || []).map((m) => ({
    medicineCode: m.medicineCode,
    dispensedQty: m.dispensedQty,
    serviceDate: m.serviceDate,
    prescription: {
      dose: m.prescription?.dose || '',
      frequency: m.prescription?.frequency || '',
      duration: normalizeDuration(m.prescription?.duration, { commit: true }),
      unparsed: m.prescription?.unparsed || '',
    },
  }));
  return clean;
}

async function vetByPharmacy() {
  if (!itemId.value || isLocked.value) return;
  const clearing = !!vetting.pharmacy_vetted;
  if (clearing) {
    const ok = await new Promise((resolve) => {
      $q.dialog({
        title: 'Revert pharmacy vet',
        message: 'Remove pharmacy vetted status from this claim?',
        cancel: true,
        persistent: true,
      }).onOk(() => resolve(true)).onCancel(() => resolve(false)).onDismiss(() => resolve(false));
    });
    if (!ok) return;
  }
  vettingPharmacy.value = true;
  try {
    if (!clearing) {
      // Same completeness rules as save/finalize — persist first so vet uses current drug data
      const clean = await buildGhimsSavePayload('pharmacy vetting');
      await claimsAPI.updateGhimsImportItem(itemId.value, clean);
    }
    const res = await claimsAPI.vetGhimsImportItem(itemId.value, 'pharmacy', clearing);
    applyVettingFromItem(res.data || {});
    $q.notify({
      type: 'positive',
      message: clearing ? 'Pharmacy vet removed' : 'Pharmacy vet recorded',
    });
    loadAuditTrail();
  } catch (e) {
    $q.notify({
      type: 'negative',
      multiLine: true,
      timeout: 12000,
      message: e.response?.data?.detail || e.message || 'Failed to update pharmacy vet',
    });
  } finally {
    vettingPharmacy.value = false;
  }
}

async function vetByDoctor() {
  if (!itemId.value || isLocked.value) return;
  const clearing = !!vetting.doctor_vetted;
  if (clearing) {
    const ok = await new Promise((resolve) => {
      $q.dialog({
        title: 'Revert doctor vet',
        message: 'Remove doctor vetted status from this claim?',
        cancel: true,
        persistent: true,
      }).onOk(() => resolve(true)).onCancel(() => resolve(false)).onDismiss(() => resolve(false));
    });
    if (!ok) return;
  }
  vettingDoctor.value = true;
  try {
    if (!clearing) {
      const clean = await buildGhimsSavePayload('doctor vetting');
      await claimsAPI.updateGhimsImportItem(itemId.value, clean);
    }
    const res = await claimsAPI.vetGhimsImportItem(itemId.value, 'doctor', clearing);
    applyVettingFromItem(res.data || {});
    $q.notify({
      type: 'positive',
      message: clearing ? 'Doctor vet removed' : 'Doctor vet recorded',
    });
    loadAuditTrail();
  } catch (e) {
    $q.notify({
      type: 'negative',
      multiLine: true,
      timeout: 12000,
      message: e.response?.data?.detail || e.message || 'Failed to update doctor vet',
    });
  } finally {
    vettingDoctor.value = false;
  }
}
const fetchingClaimCcc = ref(false);
const convertingGhanaCard = ref(false);
const loadingTemplates = ref(false);
const applyingTemplate = ref(false);
const savingTemplate = ref(false);
const showApplyTemplateDialog = ref(false);
const showSaveTemplateDialog = ref(false);
const matchedTemplates = ref([]);
const matchedTemplateIds = ref(new Set());
const templatesHaveExactMatch = ref(false);
const selectedApplyTemplate = ref(null);
const applyTemplateServiceDate = ref('');
const applyMedServiceDates = ref([]);
const selectedApplyInvIndexes = ref([]);
const selectedApplyMedIndexes = ref([]);
const selectedSaveInvIndexes = ref([]);
const selectedSaveMedIndexes = ref([]);
const saveTemplateForm = ref({ name: '', match_keywords: '', is_shared: true });
const status = ref('draft');
const flagComment = ref('');
const principalDiagnosisIndex = ref(-1);
const itemId = ref(Number(props.embedded ? props.embeddedItemId : route.params.itemId));
const diagnosisSearchOptions = ref([]);
const investigationSearchOptions = ref([]);

const serviceTypeOptions = [
  { label: 'OPD', value: 'OPD' },
  { label: 'IPD', value: 'IPD' },
];
const attendanceTypeOptions = [
  { label: 'EAE', value: 'EAE' },
  { label: 'CFU', value: 'CFU' },
  { label: 'ANC', value: 'ANC' },
  { label: 'PNC', value: 'PNC' },
];
const SPECIALTY_ATTENDED_CODES = [
  'ASUR', 'DENT', 'ENTH', 'MEDI', 'OBGY', 'OPDC', 'OPHT', 'ORTH', 'PAED', 'PSUR', 'RSUR',
];
const specialtyAttendedOptions = computed(() => {
  const base = SPECIALTY_ATTENDED_CODES.map((code) => ({ label: code, value: code }));
  const current = String(payload.specialtyAttended || '').trim().toUpperCase();
  if (current && !SPECIALTY_ATTENDED_CODES.includes(current)) {
    return [{ label: current, value: current }, ...base];
  }
  return base;
});
const procedureSearchOptions = ref([]);
const medicineSearchOptions = ref([]);
const ghimsCompareOpen = ref(false);
const ghimsCompareLoading = ref(false);
const ghimsCompareError = ref('');
const ghimsCompare = ref(null);
const ghimsAddingKey = ref('');
const COMPARE_WINDOW_KEY = 'ghims_compare_window';
const COMPARE_MIN_W = 420;
const COMPARE_MIN_H = 280;
const ghimsCompareMaximized = ref(false);
const ghimsCompareMinimized = ref(false);
let ghimsCompareResize = null;

function clampGhimsCompareSize(width, height) {
  const maxW = Math.max(COMPARE_MIN_W, window.innerWidth - 16);
  const maxH = Math.max(COMPARE_MIN_H, window.innerHeight - 16);
  return {
    w: Math.min(maxW, Math.max(COMPARE_MIN_W, Math.round(width))),
    h: Math.min(maxH, Math.max(COMPARE_MIN_H, Math.round(height))),
  };
}

function defaultGhimsCompareSize() {
  return clampGhimsCompareSize(window.innerWidth * 0.92, window.innerHeight * 0.88);
}

function readGhimsCompareSize() {
  try {
    const raw = localStorage.getItem(COMPARE_WINDOW_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (parsed && parsed.w && parsed.h) return clampGhimsCompareSize(parsed.w, parsed.h);
    }
  } catch {
    /* ignore bad saved size */
  }
  return typeof window === 'undefined' ? { w: 1180, h: 760 } : defaultGhimsCompareSize();
}

const ghimsCompareSize = ref(readGhimsCompareSize());

function persistGhimsCompareSize() {
  try {
    localStorage.setItem(COMPARE_WINDOW_KEY, JSON.stringify(ghimsCompareSize.value));
  } catch {
    /* ignore quota */
  }
}

const ghimsCompareShellStyle = computed(() => {
  if (ghimsCompareMaximized.value) {
    return { width: '100%', height: '100%', maxHeight: '100%' };
  }
  if (ghimsCompareMinimized.value) {
    return { width: 'min(420px, 92vw)', height: 'auto', maxHeight: 'none' };
  }
  return {
    width: `${ghimsCompareSize.value.w}px`,
    height: `${ghimsCompareSize.value.h}px`,
    maxHeight: 'none',
  };
});

function toggleGhimsCompareMinimize() {
  if (ghimsCompareMinimized.value) {
    ghimsCompareMinimized.value = false;
    return;
  }
  ghimsCompareMinimized.value = true;
  ghimsCompareMaximized.value = false;
}

function toggleGhimsCompareMaximize() {
  if (ghimsCompareMinimized.value) {
    ghimsCompareMinimized.value = false;
    ghimsCompareMaximized.value = true;
    return;
  }
  ghimsCompareMaximized.value = !ghimsCompareMaximized.value;
}

function onGhimsCompareHide() {
  stopGhimsCompareResize();
  ghimsCompareMinimized.value = false;
  ghimsCompareMaximized.value = false;
}

function startGhimsCompareResize(edge, event) {
  if (ghimsCompareMaximized.value || ghimsCompareMinimized.value) return;
  ghimsCompareResize = {
    edge,
    startX: event.clientX,
    startY: event.clientY,
    startW: ghimsCompareSize.value.w,
    startH: ghimsCompareSize.value.h,
  };
  window.addEventListener('mousemove', onGhimsCompareResizeMove);
  window.addEventListener('mouseup', stopGhimsCompareResize);
}

function onGhimsCompareResizeMove(event) {
  if (!ghimsCompareResize) return;
  const dx = event.clientX - ghimsCompareResize.startX;
  const dy = event.clientY - ghimsCompareResize.startY;
  let nextW = ghimsCompareResize.startW;
  let nextH = ghimsCompareResize.startH;
  const edge = ghimsCompareResize.edge;
  if (edge.includes('e')) nextW = ghimsCompareResize.startW + dx;
  if (edge.includes('w')) nextW = ghimsCompareResize.startW - dx;
  if (edge.includes('s')) nextH = ghimsCompareResize.startH + dy;
  if (edge.includes('n')) nextH = ghimsCompareResize.startH - dy;
  ghimsCompareSize.value = clampGhimsCompareSize(nextW, nextH);
}

function stopGhimsCompareResize() {
  if (!ghimsCompareResize) {
    window.removeEventListener('mousemove', onGhimsCompareResizeMove);
    window.removeEventListener('mouseup', stopGhimsCompareResize);
    return;
  }
  ghimsCompareResize = null;
  window.removeEventListener('mousemove', onGhimsCompareResizeMove);
  window.removeEventListener('mouseup', stopGhimsCompareResize);
  persistGhimsCompareSize();
}

onBeforeUnmount(() => {
  stopGhimsCompareResize();
});

const ghimsCompareSections = computed(() => {
  const gaps = ghimsCompare.value?.gaps || {};
  return [
    { key: 'diagnoses', title: 'Diagnoses', data: gaps.diagnoses },
    { key: 'medicines', title: 'Medicines', data: gaps.medicines },
    { key: 'investigations', title: 'Investigations / labs', data: gaps.investigations },
    { key: 'procedures', title: 'Procedures', data: gaps.procedures },
  ];
});

const payload = reactive({
  claimID: '', claimCheckCode: '', memberNo: '', ghanaCard: '', hin: '',
  surname: '', otherNames: '', dateOfBirth: '',
  typeOfService: '', typeOfAttendance: '', specialtyAttended: '', diagnoses: [], medicines: [],
});

const claimNav = computed(() => getGhimsNavPosition(itemId.value));

const ghimsDisplayName = computed(() => {
  const parts = [payload.otherNames, payload.surname].map((x) => String(x || '').trim()).filter(Boolean);
  return parts.join(' ') || 'Imported claim';
});

const clientAgeLabel = computed(() => formatAgeFromDateOfBirth(payload.dateOfBirth));

const ghimsInitials = computed(() => {
  const bits = ghimsDisplayName.value.split(/\s+/).filter(Boolean);
  if (!bits.length) return 'IC';
  if (bits.length === 1) return bits[0].slice(0, 2).toUpperCase();
  return `${bits[0][0] || ''}${bits[bits.length - 1][0] || ''}`.toUpperCase();
});

function goBackFromClaim() {
  if (props.embedded) {
    emit('close');
    return;
  }
  $router.back();
}

function goToAdjacentClaim(targetId) {
  if (!targetId || loading.value) return;
  if (props.embedded) {
    itemId.value = Number(targetId);
    emit('item-changed', itemId.value);
    load();
    return;
  }
  $router.push({ path: `/claims/ghims-import/item/${targetId}` });
}

const isMemberNoGhanaCard = computed(() => isGhanaCard(payload.memberNo));
const showConvertToHin = computed(
  () => isMemberNoGhanaCard.value || (isGhanaCard(payload.ghanaCard) && !String(payload.memberNo || '').trim())
);

const canGetGhimsCcc = computed(() =>
  canFetchClaimCcc({
    memberNo: payload.memberNo,
    ghanaCard: payload.ghanaCard,
  })
);

const serviceDateSnapshot = ref([]);
let skipServiceDateRebase = false;

function syncGhimsServiceDateSnapshot() {
  serviceDateSnapshot.value = [...(payload.dateOfService || [])];
}

function onGhimsServiceDatesChanged() {
  if (skipServiceDateRebase || loading.value) return;

  const prev = serviceDateSnapshot.value;
  const curr = payload.dateOfService || [];
  if (JSON.stringify(prev) === JSON.stringify(curr)) return;

  const type = String(payload.typeOfService || 'OPD').toUpperCase();
  const newFirst = curr[0] || '';
  if (!newFirst) {
    syncGhimsServiceDateSnapshot();
    return;
  }

  if (type === 'IPD') {
    const firstChanged = (prev[0] || '') !== (curr[0] || '');
    const secondChanged = (prev[1] || '') !== (curr[1] || '');
    if (!firstChanged && !secondChanged) {
      syncGhimsServiceDateSnapshot();
      return;
    }
  } else if ((prev[0] || '') === newFirst) {
    syncGhimsServiceDateSnapshot();
    return;
  }

  skipServiceDateRebase = true;
  applyServiceDateChangeToGhimsPayload(payload, prev);
  syncGhimsServiceDateSnapshot();
  skipServiceDateRebase = false;
}

watch(
  () => payload.dateOfService?.map((d) => d || ''),
  onGhimsServiceDatesChanged,
  { deep: true }
);

function emptyClaimitBySection() {
  return {
    client: [],
    provider: [],
    services: [],
    procedures: [],
    diagnosis: [],
    investigations: [],
    medicines: [],
    other: [],
  };
}

const claimitErrors = ref({ messages: [], by_section: emptyClaimitBySection() });

const claimSummary = ref([
  { index: 0, type: 'A In-Patient', gdrg_code: '', tariff_amount: 0 },
  { index: 1, type: 'B Out-Patient', gdrg_code: '', tariff_amount: 0 },
  { index: 2, type: 'C Investigations', gdrg_code: '', tariff_amount: 0 },
  { index: 3, type: 'D Pharmacy', gdrg_code: '', tariff_amount: 0 },
  { index: 4, type: 'TOTAL', gdrg_code: '', tariff_amount: 0 },
]);

const summaryColumns = [
  { name: 'type', label: 'Type of Service', field: 'type', align: 'left' },
  { name: 'gdrg_code', label: 'G-DRG/Code', field: 'gdrg_code', align: 'left' },
  { name: 'tariff_amount', label: 'Tariff Amount', field: 'tariff_amount', align: 'right' },
];

const totalClaimAmount = computed(() =>
  claimSummary.value
    .filter((item) => item.type !== 'TOTAL')
    .reduce((sum, item) => sum + (Number(item.tariff_amount) || 0), 0)
);

const getClaimPrice = (item) => {
  if (!item) return 0;
  return Number(item.claim_amount ?? item.nhia_app ?? item.base_rate ?? item.insured_price ?? 0) || 0;
};

function withServiceOptionLabel(item) {
  if (!item || typeof item !== 'object') return item;
  if (item.optionLabel) return item;
  const name = item.service_name || item.item_name || '';
  const code = item.g_drg_code || item.item_code || '';
  const optionLabel = (name && code) ? `${name} (${code})` : (name || code);
  return { ...item, optionLabel };
}

function withProductOptionLabel(item) {
  if (!item || typeof item !== 'object') return item;
  if (item.optionLabel) return item;
  const name = item.product_name || item.item_name || '';
  const code = item.medication_code || item.item_code || '';
  const optionLabel = (name && code) ? `${name} (${code})` : (name || code);
  return { ...item, optionLabel };
}

const formatCurrency = (amount) => {
  if (amount == null || Number.isNaN(Number(amount))) return 'N/A';
  return new Intl.NumberFormat('en-GH', { style: 'currency', currency: 'GHS' }).format(Number(amount));
};

function applyClaimSummaryFromApi(summary) {
  if (!summary) {
    recalculateClaimSummary();
    return;
  }
  claimSummary.value[0].tariff_amount = summary.inpatient_amount || 0;
  claimSummary.value[1].tariff_amount = summary.outpatient_amount || 0;
  claimSummary.value[2].tariff_amount = summary.investigations_amount || 0;
  claimSummary.value[3].tariff_amount = summary.pharmacy_amount || 0;
  claimSummary.value[4].tariff_amount = summary.total_amount ?? totalClaimAmount.value;
}

function recalculateClaimSummary() {
  const tos = String(payload.typeOfService || 'OPD').toUpperCase();

  let procedureTotal = 0;
  for (const proc of payload.procedures || []) {
    const code = String(proc.gdrgCode || '').trim();
    if (!code) continue;
    if (proc._selectedOption) procedureTotal += getClaimPrice(proc._selectedOption);
  }

  let inpatient = tos === 'IPD' ? procedureTotal : 0;
  let outpatient = tos === 'OPD' ? procedureTotal : 0;

  let investigationsTotal = 0;
  for (const inv of payload.investigations || []) {
    const code = String(inv.gdrgCode || '').trim();
    if (!code) continue;
    if (inv._selectedOption) investigationsTotal += getClaimPrice(inv._selectedOption);
  }

  let pharmacyTotal = 0;
  for (const med of payload.medicines || []) {
    const code = String(med.medicineCode || '').trim();
    let qty = Number(med.dispensedQty) || 0;
    if (code && qty > 0 && med._selectedOption) {
      pharmacyTotal += getClaimPrice(med._selectedOption) * qty;
    }
  }

  claimSummary.value[0].tariff_amount = inpatient;
  claimSummary.value[1].tariff_amount = outpatient;
  claimSummary.value[2].tariff_amount = investigationsTotal;
  claimSummary.value[3].tariff_amount = pharmacyTotal;
  claimSummary.value[4].tariff_amount = inpatient + outpatient + investigationsTotal + pharmacyTotal;
}

function addInvestigationRow() {
  payload.investigations.push({
    serviceDate: firstClaimServiceDate(),
    gdrgCode: '',
  });
}

function addMedicine() {
  payload.medicines.push({
    medicineCode: '',
    dispensedQty: '',
    serviceDate: firstClaimServiceDate(),
    prescription: { dose: '', frequency: '', duration: '', unparsed: '' },
  });
}

function syncIncludesPharmacy() {
  payload.includesPharmacy = (payload.medicines || []).length > 0 ? '1' : '0';
}

const filterInvestigationSearch = (val, update) => {
  update(async () => {
    if (!val || val.length < 1) {
      investigationSearchOptions.value = [];
      return;
    }
    try {
      const res = await priceListAPI.search(val, undefined, 'procedure');
      investigationSearchOptions.value = (res.data || []).map((item) => ({
        ...item,
        optionLabel: `${item.service_name || item.item_name || ''} (${item.g_drg_code || item.item_code || ''})`,
      }));
    } catch (_) {
      investigationSearchOptions.value = [];
    }
  });
};

const filterDiagnosisSearch = (val, update) => {
  update(async () => {
    if (!val || val.length < 1) {
      diagnosisSearchOptions.value = [];
      return;
    }
    try {
      const res = await priceListAPI.searchIcd10(val, 50);
      diagnosisSearchOptions.value = (res.data || []).map((item) => ({
        ...item,
        optionLabel: `${item.icd10_code || ''} - ${item.icd10_description || ''}`.trim(),
      }));
    } catch (_) {
      diagnosisSearchOptions.value = [];
    }
  });
};

const filterProcedureSearch = (val, update) => {
  update(async () => {
    if (!val || val.length < 1) {
      procedureSearchOptions.value = [];
      return;
    }
    try {
      const [procRes, surgRes] = await Promise.all([
        priceListAPI.search(val, undefined, 'procedure'),
        priceListAPI.search(val, undefined, 'surgery'),
      ]);
      const merged = [...(procRes.data || []), ...(surgRes.data || [])];
      procedureSearchOptions.value = merged.map((item) => ({
        ...item,
        optionLabel: `${item.service_name || item.item_name || ''} (${item.g_drg_code || item.item_code || ''})`,
      }));
    } catch (_) {
      procedureSearchOptions.value = [];
    }
  });
};

const filterMedicineSearch = (val, update) => {
  update(async () => {
    if (!val || val.length < 1) {
      medicineSearchOptions.value = [];
      return;
    }
    try {
      const res = await priceListAPI.search(val, undefined, 'product');
      medicineSearchOptions.value = (res.data || []).map((item) => ({
        ...item,
        optionLabel: `${item.product_name || item.item_name || ''} (${item.medication_code || item.item_code || ''})`,
      }));
    } catch (_) {
      medicineSearchOptions.value = [];
    }
  });
};

function onInvestigationSelect(index, val) {
  const row = payload.investigations[index];
  if (!row) return;
  if (!val) {
    row.gdrgCode = '';
    row._serviceName = '';
    row._selectedOption = null;
    recalculateClaimSummary();
    return;
  }
  if (typeof val === 'object') {
    row.gdrgCode = val.g_drg_code || val.item_code || row.gdrgCode || '';
    row._serviceName = val.service_name || val.item_name || row._serviceName || '';
    row._selectedOption = withServiceOptionLabel(val);
    if (!row.serviceDate) {
      row.serviceDate = firstClaimServiceDate();
    }
    recalculateClaimSummary();
    return;
  }
}

async function onDiagnosisSelect(index, val) {
  const row = payload.diagnoses[index];
  if (!row) return;
  if (!val) {
    row.icd10 = '';
    row.diagnosis = '';
    row._diagnosisName = '';
    row.gdrgCode = '';
    row._drgOptions = [];
    row._selectedOption = null;
    return;
  }
  if (typeof val === 'object') {
    row.icd10 = val.icd10_code || row.icd10 || '';
    row.diagnosis = val.icd10_description || row.diagnosis || '';
    row._diagnosisName = val.icd10_description || row._diagnosisName || '';
    row._selectedOption = val;
    row._drgOptions = [];
    row._gdrgPickerOptions = undefined;

    let drgItems = [];
    const fromSearch = Array.isArray(val.drg_codes) ? val.drg_codes.filter(Boolean) : [];
    if (fromSearch.length) {
      drgItems = fromSearch.map((code) =>
        typeof code === 'string' ? { drg_code: code, drg_description: '' } : code
      );
    }
    if (row.icd10) {
      try {
        const res = await priceListAPI.getDrgCodesFromIcd10(row.icd10);
        if (Array.isArray(res.data) && res.data.length) {
          drgItems = res.data;
        }
      } catch (_) {
        /* keep search-based options */
      }
    }

    const seen = new Set();
    row._drgOptions = (drgItems || [])
      .map((d) => {
        const code = String(d.drg_code || d || '').trim();
        if (!code || seen.has(code)) return null;
        seen.add(code);
        const desc = String(d.drg_description || '').trim();
        return { label: desc ? `${code} — ${desc}` : code, value: code, desc };
      })
      .filter(Boolean);

    if (row._drgOptions.length === 1) {
      row.gdrgCode = row._drgOptions[0].value;
    } else if (row._drgOptions.length > 1) {
      const existing = String(row.gdrgCode || '').trim();
      const stillValid = row._drgOptions.some((o) => o.value === existing);
      row.gdrgCode = stillValid ? existing : '';
      $q.notify({
        type: 'info',
        message: `This ICD-10 maps to ${row._drgOptions.length} DRGs — select one or type your own in GDRG`,
        timeout: 3500,
      });
    } else {
      row.gdrgCode = val.gdrg_code || val.g_drg_code || val.drg_code || val.gdrgCode || '';
      const token = (row._gdrgFilterToken || 0) + 1;
      row._gdrgFilterToken = token;
      loadInsuranceDrgOptions(row, '', token).then((options) => {
        if (options && row._gdrgFilterToken === token && !String(row._gdrgInput || '').trim()) {
          row._gdrgPickerOptions = options;
        }
      });
    }
    if (principalDiagnosisIndex.value === index) {
      payload.principalGDRG = row.gdrgCode || '';
      syncSpecialtyFromPrincipalDiagnosis();
    }
  }
}

function specialtyFromGdrg(code) {
  const raw = String(code || '').trim().toUpperCase();
  if (!raw) return '';
  const prefix = raw.slice(0, 4);
  // ZOOM* GDRGs (e.g. dressings) always use OPDC specialty for ClaimIT
  if (prefix === 'ZOOM') return 'OPDC';
  return prefix;
}

function syncSpecialtyFromPrincipalDiagnosis() {
  const idx = principalDiagnosisIndex.value;
  const row = idx >= 0 ? payload.diagnoses?.[idx] : null;
  const gdrg = String(row?.gdrgCode || payload.principalGDRG || '').trim();
  const specialty = specialtyFromGdrg(gdrg);
  if (specialty) {
    payload.specialtyAttended = specialty;
  }
}

function descriptionList(row) {
  const many = Array.isArray(row?.drg_descriptions)
    ? row.drg_descriptions
    : (Array.isArray(row?.descriptions) ? row.descriptions : []);
  const names = [];
  const seen = new Set();
  for (const raw of many) {
    const name = String(raw || '').trim();
    const key = name.toLowerCase();
    if (!name || seen.has(key)) continue;
    seen.add(key);
    names.push(name);
  }
  if (names.length) return names;
  const one = String(row?.drg_description || row?.desc || '').trim();
  return one ? [one] : [];
}

function drgRowsToOptions(rows) {
  const seen = new Set();
  return (rows || [])
    .map((d) => {
      const code = String(d?.drg_code || d?.value || '').trim();
      if (!code || seen.has(code)) return null;
      seen.add(code);
      const descriptions = descriptionList(d);
      const desc = descriptions[0] || '';
      return { label: desc ? `${code} — ${desc}` : code, value: code, desc, descriptions };
    })
    .filter(Boolean);
}

function mergeDrgOptions(groups) {
  const byCode = new Map();
  for (const opt of groups.flat()) {
    const code = String(opt?.value || '').trim();
    if (!code) continue;
    const key = code.toUpperCase();
    const names = descriptionList(opt);
    const existing = byCode.get(key);
    if (!existing) {
      byCode.set(key, {
        label: names[0] ? `${code} — ${names[0]}` : code,
        value: code,
        desc: names[0] || '',
        descriptions: names,
      });
      continue;
    }
    const seen = new Set(existing.descriptions.map((name) => name.toLowerCase()));
    for (const name of names) {
      if (seen.has(name.toLowerCase())) continue;
      seen.add(name.toLowerCase());
      existing.descriptions.push(name);
    }
    existing.desc = existing.descriptions[0] || '';
  }
  return [...byCode.values()];
}

function gdrgSelectOptions(row) {
  const opts = Array.isArray(row?._gdrgPickerOptions)
    ? row._gdrgPickerOptions
    : (row?._drgOptions || []);
  const current = String(row?.gdrgCode || '').trim();
  if (current && !opts.some((o) => o.value === current)) {
    return [{ label: current, value: current }, ...opts];
  }
  return opts;
}

function gdrgFieldHint(row) {
  const n = (row?._drgOptions || []).length;
  if (n === 1) return 'Filled from the diagnosis mapping. Type to search other insurance DRGs.';
  if (n > 1) return 'This diagnosis maps to more than one DRG. Type to filter, or search the full insurance list.';
  return 'Not mapped. Open the list, or type so DRGs that start with that text come first.';
}

function mappedDrgMatches(row, needle) {
  const mapped = Array.isArray(row?._drgOptions) ? row._drgOptions : [];
  if (!needle) return mapped;
  return mapped.filter((o) => {
    const code = String(o.value || '').toLowerCase();
    const label = String(o.label || '').toLowerCase();
    return code.startsWith(needle) || label.includes(needle);
  });
}

async function loadInsuranceDrgOptions(row, needle, token) {
  const mappedMatches = mappedDrgMatches(row, needle);
  let catalog = [];
  try {
    const res = await priceListAPI.searchDrgCodes(needle, 60);
    catalog = drgRowsToOptions(res.data);
  } catch (_) {
    catalog = [];
  }
  if (token != null && row._gdrgFilterToken !== token) return null;
  const starts = [];
  const rest = [];
  for (const opt of catalog) {
    const code = String(opt.value || '');
    if (!needle || code.toLowerCase().startsWith(needle)) starts.push(opt);
    else rest.push(opt);
  }
  // A typed search stays on codes that begin with that text. The rest of the
  // catalog is only for an empty search, so the list cannot jump back to ASUR.
  // Names for the same code are combined so every mapped description is visible.
  const ordered = needle ? [...mappedMatches, ...starts] : [...mappedMatches, ...starts, ...rest];
  return mergeDrgOptions([ordered]);
}

function filterDiagnosisGdrg(index, val, update, abort) {
  const row = payload.diagnoses[index];
  if (!row) {
    abort?.();
    return;
  }
  const needle = String(val || '').trim().toLowerCase();
  const typed = String(row._gdrgInput || '').trim();
  // The menu refreshes and asks for every DRG while the box still says OPDC.
  // Keep the filtered list instead of jumping back to ASUR.
  if (!needle && (typed || (row._gdrgHoldTypedUntil && Date.now() < row._gdrgHoldTypedUntil))) {
    abort?.();
    return;
  }
  const token = (row._gdrgFilterToken || 0) + 1;
  row._gdrgFilterToken = token;
  const mappedMatches = mappedDrgMatches(row, needle);
  if (!needle && mappedMatches.length) {
    update(() => {
      if (row._gdrgFilterToken !== token) return;
      row._gdrgPickerOptions = mappedMatches;
    });
    return;
  }
  loadInsuranceDrgOptions(row, needle, token).then((options) => {
    if (options == null || row._gdrgFilterToken !== token) return;
    update(() => {
      if (row._gdrgFilterToken !== token) return;
      row._gdrgPickerOptions = options;
      if (needle) row._gdrgHoldTypedUntil = Date.now() + 800;
    });
  });
}

function onDiagnosisGdrgPicked(index, val) {
  const row = payload.diagnoses[index];
  if (!row) return;
  if (val && typeof val === 'object') {
    row.gdrgCode = val.value || val.drg_code || '';
  } else {
    row.gdrgCode = val || '';
  }
  if (!row.gdrgCode) row._gdrgHoldTypedUntil = 0;
  onDiagnosisGdrgEdited(index);
}

function onDiagnosisGdrgEdited(index) {
  if (principalDiagnosisIndex.value !== index) return;
  const row = payload.diagnoses[index];
  payload.principalGDRG = row?.gdrgCode || '';
  syncSpecialtyFromPrincipalDiagnosis();
}

function moveDiagnosisToFirst(index) {
  const list = payload.diagnoses || [];
  if (index <= 0 || index >= list.length) return;
  const [row] = list.splice(index, 1);
  list.unshift(row);
}

function reorderDiagnosesWithPrincipalFirst({ syncSpecialty = false } = {}) {
  const list = payload.diagnoses || [];
  if (!list.length) {
    principalDiagnosisIndex.value = -1;
    return;
  }
  const principalGdrg = String(payload.principalGDRG || '').trim();
  if (!principalGdrg) {
    principalDiagnosisIndex.value = -1;
    return;
  }
  const idx = list.findIndex((d) => String(d?.gdrgCode || '').trim() === principalGdrg);
  if (idx > 0) moveDiagnosisToFirst(idx);
  principalDiagnosisIndex.value = idx >= 0 ? 0 : -1;
  if (syncSpecialty) {
    syncSpecialtyFromPrincipalDiagnosis();
  } else if (String(payload.specialtyAttended || '').trim().toUpperCase() === 'ZOOM') {
    // Legacy claims may still have ZOOM stored — normalize to OPDC
    payload.specialtyAttended = 'OPDC';
  } else if (String(payload.specialtyAttended || '').trim().toUpperCase() === 'OPTH') {
    // Typo legacy specialty code — NHIA ophthalmology specialty is OPHT
    payload.specialtyAttended = 'OPHT';
  }
}

function setPrincipalDiagnosis(index, checked) {
  if (!checked) {
    if (principalDiagnosisIndex.value === index) {
      principalDiagnosisIndex.value = -1;
      payload.principalGDRG = '';
    }
    return;
  }
  moveDiagnosisToFirst(index);
  principalDiagnosisIndex.value = 0;
  const row = payload.diagnoses[0];
  payload.principalGDRG = row?.gdrgCode || '';
  syncSpecialtyFromPrincipalDiagnosis();
}

const principalDiagnosisLabel = computed(() => {
  const idx = principalDiagnosisIndex.value;
  const row = idx >= 0 ? payload.diagnoses?.[idx] : null;
  if (!row) return '';
  const name = row._diagnosisName || row.diagnosis || '';
  const icd = row.icd10 || '';
  const gdrg = row.gdrgCode || '';
  return [name, icd, gdrg].filter(Boolean).join(' · ');
});

const applyInvChoices = computed(() =>
  (selectedApplyTemplate.value?.investigations || []).map((item, i) => {
    const row = investigationFromTemplateItem(item);
    const exists = findExistingClaimItemIndex(
      payload.investigations,
      { code: row.gdrgCode, name: row._serviceName },
      { getCode: (x) => x.gdrgCode || x.gdrg, getName: (x) => x._serviceName || x.serviceName }
    ) >= 0;
    return {
      label: `${item.serviceName || item._serviceName || 'Investigation'} (${item.gdrgCode || item.gdrg || '—'})${exists ? ' · already on claim (adds another line)' : ''}`,
      value: i,
    };
  })
);
const applyMedChoices = computed(() =>
  (selectedApplyTemplate.value?.medicines || []).map((item, i) => {
    const row = medicineFromTemplateItem(item);
    const exists = findExistingClaimItemIndex(
      payload.medicines,
      { code: row.medicineCode, name: row._serviceName },
      {
        getCode: (x) => x.medicineCode || x.code,
        getName: (x) => x._serviceName || x._selectedOption?.product_name,
      }
    ) >= 0;
    return {
      label: `${item.serviceName || item._serviceName || 'Medicine'} (${item.medicineCode || item.code || '—'})${exists ? ' · already on claim (adds another line)' : ''}`,
      value: i,
    };
  })
);

const saveInvChoices = computed(() =>
  (payload.investigations || [])
    .map((inv, i) => ({ inv, i }))
    .filter(({ inv }) => String(inv?.gdrgCode || inv?._serviceName || '').trim())
    .map(({ inv, i }) => ({
      label: `${inv._serviceName || 'Investigation'} (${inv.gdrgCode || '—'})`,
      value: i,
    }))
);
const saveMedChoices = computed(() =>
  (payload.medicines || [])
    .map((med, i) => ({ med, i }))
    .filter(({ med }) => String(med?.medicineCode || med?._serviceName || '').trim())
    .map(({ med, i }) => ({
      label: `${med._serviceName || 'Medicine'} (${med.medicineCode || '—'})`,
      value: i,
    }))
);

function getPrincipalDiagnosisSnapshot() {
  const idx = principalDiagnosisIndex.value;
  const row = idx >= 0 ? payload.diagnoses?.[idx] : null;
  if (!row) return null;
  return {
    icd10: row.icd10 || '',
    diagnosis: row._diagnosisName || row.diagnosis || '',
    gdrg: row.gdrgCode || '',
  };
}

async function openApplyTemplate() {
  const snap = getPrincipalDiagnosisSnapshot();
  if (!snap) {
    $q.notify({ type: 'warning', message: 'Select a principal diagnosis first' });
    return;
  }
  loadingTemplates.value = true;
  selectedApplyTemplate.value = null;
  try {
    const [matchRes, listRes] = await Promise.all([
      claimsAPI.matchDiagnosisTemplates(snap),
      claimsAPI.listDiagnosisTemplates({ active_only: true }),
    ]);
    const merged = mergeMatchedAndAllTemplates(matchRes.data || [], listRes.data || []);
    matchedTemplates.value = merged.templates;
    matchedTemplateIds.value = merged.matchedIds;
    templatesHaveExactMatch.value = merged.hasExactMatch;
    showApplyTemplateDialog.value = true;
  } catch (e) {
    $q.notify({ type: 'negative', message: e.response?.data?.detail || 'Failed to load templates' });
  } finally {
    loadingTemplates.value = false;
  }
}

function applySelectTemplate(t) {
  selectedApplyTemplate.value = t;
  const defaultDate = firstClaimServiceDate();
  applyTemplateServiceDate.value = defaultDate;
  const invCount = (t.investigations || []).length;
  const medCount = (t.medicines || []).length;
  selectedApplyInvIndexes.value = Array.from({ length: invCount }, (_, i) => i);
  selectedApplyMedIndexes.value = Array.from({ length: medCount }, (_, i) => i);
  applyMedServiceDates.value = Array.from({ length: medCount }, () => defaultDate);
}

function toggleApplyMed(index, checked) {
  const set = new Set(selectedApplyMedIndexes.value || []);
  if (checked) set.add(index);
  else set.delete(index);
  selectedApplyMedIndexes.value = [...set].sort((a, b) => a - b);
  if (checked && !String(applyMedServiceDates.value[index] || '').trim()) {
    const dates = [...(applyMedServiceDates.value || [])];
    dates[index] = applyTemplateServiceDate.value || firstClaimServiceDate();
    applyMedServiceDates.value = dates;
  }
}

function selectApplyTemplate(t) {
  if (!t) return;
  if (matchedTemplateIds.value.has(t.id)) {
    applySelectTemplate(t);
    return;
  }
  $q.dialog({
    title: 'Template not mapped to this diagnosis',
    message:
      'This template does not map to the selected diagnosis. You can still go ahead and choose it, then pick which investigations and medicines to add.',
    cancel: { label: 'Cancel', flat: true },
    ok: { label: 'Continue', color: 'primary', unelevated: true },
    persistent: true,
  }).onOk(() => {
    applySelectTemplate(t);
  });
}

function closeApplyTemplate() {
  showApplyTemplateDialog.value = false;
  selectedApplyTemplate.value = null;
  applyTemplateServiceDate.value = '';
  applyMedServiceDates.value = [];
  matchedTemplates.value = [];
  matchedTemplateIds.value = new Set();
  templatesHaveExactMatch.value = false;
}

async function confirmApplyTemplate() {
  const t = selectedApplyTemplate.value;
  if (!t || applyingTemplate.value) return;
  const invs = t.investigations || [];
  const meds = t.medicines || [];
  const pickInv = new Set(selectedApplyInvIndexes.value || []);
  const pickMed = new Set(selectedApplyMedIndexes.value || []);
  const invServiceDate = String(applyTemplateServiceDate.value || firstClaimServiceDate() || '').trim();

  if (pickInv.size && !invServiceDate) {
    $q.notify({ type: 'warning', message: 'Choose a service date for investigations' });
    return;
  }
  for (const i of pickMed) {
    const medDate = String(applyMedServiceDates.value?.[i] || '').trim();
    if (!medDate) {
      $q.notify({ type: 'warning', message: 'Set a date for each selected medicine' });
      return;
    }
  }

  applyingTemplate.value = true;
  let added = 0;

  try {
    for (const i of pickInv) {
      const item = invs[i];
      if (!item) continue;
      const row = investigationFromTemplateItem(item, invServiceDate);
      if (!row.gdrgCode && !row._serviceName) continue;
      payload.investigations.push(row);
      added += 1;
    }
    for (const i of pickMed) {
      const item = meds[i];
      if (!item) continue;
      const medDate = String(applyMedServiceDates.value?.[i] || '').trim();
      const row = medicineFromTemplateItem(item, medDate);
      if (!row.medicineCode && !row._serviceName) continue;
      payload.medicines.push(row);
      syncPrescriptionUnparsed(row);
      added += 1;
    }
    syncIncludesPharmacy();
    await resolveServiceNames();
    recalculateClaimSummary();
    closeApplyTemplate();
    $q.notify({
      type: 'positive',
      message: added
        ? `Added ${added} template item(s) — review and edit as needed`
        : 'No template items to apply',
    });
  } finally {
    applyingTemplate.value = false;
  }
}

function openSaveTemplate() {
  const snap = getPrincipalDiagnosisSnapshot();
  if (!snap) {
    $q.notify({ type: 'warning', message: 'Select a principal diagnosis first' });
    return;
  }
  const match = buildTemplateMatchFromPrincipal(snap);
  saveTemplateForm.value = {
    name: snap.diagnosis || snap.icd10 || 'Diagnosis template',
    match_keywords: match.match_keywords,
    is_shared: true,
    ...match,
  };
  selectedSaveInvIndexes.value = saveInvChoices.value.map((o) => o.value);
  selectedSaveMedIndexes.value = saveMedChoices.value.map((o) => o.value);
  showSaveTemplateDialog.value = true;
}

async function confirmSaveTemplate() {
  const name = String(saveTemplateForm.value.name || '').trim();
  if (!name) {
    $q.notify({ type: 'warning', message: 'Template name is required' });
    return;
  }
  const invPick = new Set(selectedSaveInvIndexes.value || []);
  const medPick = new Set(selectedSaveMedIndexes.value || []);
  const investigations = (payload.investigations || [])
    .filter((_, i) => invPick.has(i))
    .map(serializeInvestigationForTemplate)
    .filter((x) => x.gdrgCode || x.serviceName);
  const medicines = (payload.medicines || [])
    .filter((_, i) => medPick.has(i))
    .map(serializeMedicineForTemplate)
    .filter((x) => x.medicineCode || x.serviceName);
  if (!investigations.length && !medicines.length) {
    $q.notify({ type: 'warning', message: 'Tick at least one investigation or medicine' });
    return;
  }
  savingTemplate.value = true;
  try {
    await claimsAPI.createDiagnosisTemplate({
      name,
      description: `From claim ${payload.claimID || ''}`.trim(),
      match_icd10: saveTemplateForm.value.match_icd10,
      match_diagnosis: saveTemplateForm.value.match_diagnosis,
      match_gdrg_prefix: saveTemplateForm.value.match_gdrg_prefix,
      match_keywords: saveTemplateForm.value.match_keywords,
      sample_icd10: saveTemplateForm.value.sample_icd10,
      sample_diagnosis: saveTemplateForm.value.sample_diagnosis,
      sample_gdrg: saveTemplateForm.value.sample_gdrg,
      investigations,
      medicines,
      is_shared: !!saveTemplateForm.value.is_shared,
      is_active: true,
    });
    showSaveTemplateDialog.value = false;
    $q.notify({ type: 'positive', message: 'Diagnosis template saved' });
  } catch (e) {
    $q.notify({ type: 'negative', message: e.response?.data?.detail || 'Failed to save template' });
  } finally {
    savingTemplate.value = false;
  }
}

function removeDiagnosis(index) {
  payload.diagnoses.splice(index, 1);
  if (principalDiagnosisIndex.value === index) {
    principalDiagnosisIndex.value = -1;
    payload.principalGDRG = '';
    return;
  }
  if (principalDiagnosisIndex.value > index) {
    principalDiagnosisIndex.value -= 1;
  }
}

function onProcedureSelect(index, val) {
  const row = payload.procedures[index];
  if (!row) return;
  if (!val) {
    row.gdrgCode = '';
    row._serviceName = '';
    row.description = '';
    row.icd10 = '';
    row.diagnosis = '';
    row.is_principal = false;
    row._selectedOption = null;
    syncPrincipalFromProcedures();
    recalculateClaimSummary();
    return;
  }
  if (typeof val === 'object') {
    row.gdrgCode = val.g_drg_code || val.item_code || row.gdrgCode || '';
    row._serviceName = val.service_name || val.item_name || row._serviceName || '';
    if (!row.description) row.description = row._serviceName || '';
    row._selectedOption = withServiceOptionLabel(val);
    if (!row.serviceDate) {
      row.serviceDate = firstClaimServiceDate();
    }
    if (row.icd10 && row.gdrgCode) {
      upsertDiagnosisFromProcedure(row);
    }
    syncPrincipalFromProcedures();
    recalculateClaimSummary();
    return;
  }
}

function firstClaimServiceDate() {
  const dates = (payload.dateOfService || [])
    .map((d) => String(d || '').trim())
    .filter(Boolean)
    .sort();
  return dates[0] || '';
}

const filledProcedures = computed(() =>
  (payload.procedures || []).filter(
    (p) => String(p.description || p._serviceName || p.gdrgCode || '').trim()
  )
);

const showProcedurePrincipalPicker = computed(() => filledProcedures.value.length >= 2);

function upsertDiagnosisFromProcedure(proc) {
  const icd10 = String(proc.icd10 || '').trim();
  const description = String(proc.diagnosis || '').trim();
  const gdrg = String(proc.gdrgCode || '').trim();
  if (!icd10 && !description) return;

  let row = (payload.diagnoses || []).find(
    (d) => String(d.icd10 || '').trim().toUpperCase() === icd10.toUpperCase() && icd10
  );
  if (!row) {
    row = (payload.diagnoses || []).find(
      (d) => !String(d.diagnosis || d._diagnosisName || '').trim() && !String(d.icd10 || '').trim()
    );
  }
  if (!row) {
    row = { icd10: '', gdrgCode: '', diagnosis: '', _diagnosisName: '' };
    payload.diagnoses.push(row);
  }
  row.icd10 = icd10 || row.icd10;
  row.diagnosis = description || row.diagnosis;
  row._diagnosisName = description || row._diagnosisName || '';
  if (gdrg) row.gdrgCode = gdrg;
}

function syncPrincipalFromProcedures() {
  const filled = filledProcedures.value;
  if (!filled.length) return;

  if (filled.length === 1) {
    (payload.procedures || []).forEach((p) => {
      p.is_principal = p === filled[0];
    });
  }

  let principal = filled.find((p) => p.is_principal);
  if (!principal && filled.length === 1) {
    principal = filled[0];
    principal.is_principal = true;
  }
  if (!principal) return;

  const gdrg = String(principal.gdrgCode || '').trim();
  if (gdrg) {
    payload.principalGDRG = gdrg;
  }
  if (principal.icd10 || principal.diagnosis) {
    upsertDiagnosisFromProcedure(principal);
  }

  const principalIcd = String(principal.icd10 || '').trim().toUpperCase();
  const principalGdrg = String(principal.gdrgCode || '').trim();
  let principalIdx = -1;
  (payload.diagnoses || []).forEach((d, i) => {
    const matchIcd = principalIcd && String(d.icd10 || '').trim().toUpperCase() === principalIcd;
    const matchGdrg = principalGdrg && String(d.gdrgCode || '').trim() === principalGdrg;
    if (matchIcd || (matchGdrg && principalIdx < 0)) {
      if (principalIdx < 0) principalIdx = i;
    }
  });
  if (principalIdx >= 0) {
    moveDiagnosisToFirst(principalIdx);
    principalDiagnosisIndex.value = 0;
    payload.principalGDRG = payload.diagnoses[0]?.gdrgCode || gdrg || payload.principalGDRG;
  }
}

function setPrincipalProcedure(index, checked) {
  const row = payload.procedures[index];
  if (!row) return;
  if (!checked) {
    row.is_principal = false;
    return;
  }
  (payload.procedures || []).forEach((p, i) => {
    p.is_principal = i === index;
  });
  syncPrincipalFromProcedures();
}

function onProcedureGdrgChange(index) {
  const row = payload.procedures[index];
  if (!row) return;
  if (row.icd10 || row.diagnosis) {
    upsertDiagnosisFromProcedure(row);
  }
  if (row.is_principal || filledProcedures.value.length === 1) {
    syncPrincipalFromProcedures();
  }
  recalculateClaimSummary();
}

function onProcedureDiagnosisSelect(index, val) {
  const row = payload.procedures[index];
  if (!row) return;
  if (val == null || val === '') {
    row.diagnosis = '';
    row.icd10 = '';
    syncPrincipalFromProcedures();
    return;
  }
  if (typeof val === 'object') {
    row.diagnosis = val.icd10_description || '';
    row.icd10 = val.icd10_code || '';
    upsertDiagnosisFromProcedure(row);
    const filled = filledProcedures.value;
    if (filled.length === 1 || row.is_principal || !filled.some((p) => p.is_principal)) {
      row.is_principal = true;
      (payload.procedures || []).forEach((p, i) => {
        if (i !== index) p.is_principal = false;
      });
    }
    syncPrincipalFromProcedures();
  }
}

function addProcedureRow() {
  payload.procedures.push({
    serviceDate: firstClaimServiceDate(),
    gdrgCode: '',
    description: '',
    icd10: '',
    diagnosis: '',
    is_principal: false,
  });
  syncPrincipalFromProcedures();
}

function removeProcedure(index) {
  payload.procedures.splice(index, 1);
  syncPrincipalFromProcedures();
  recalculateClaimSummary();
}

function onMedicineSelect(index, val) {
  const row = payload.medicines[index];
  if (!row) return;
  if (!val) {
    row.medicineCode = '';
    row._serviceName = '';
    row._selectedOption = null;
    recalculateClaimSummary();
    return;
  }
  if (typeof val === 'object') {
    row.medicineCode = val.medication_code || val.item_code || row.medicineCode || '';
    row._serviceName = val.product_name || val.item_name || row._serviceName || '';
    row.insurance_covered = val.insurance_covered || 'yes';
    row._selectedOption = withProductOptionLabel(val);
    if (!row.serviceDate) {
      row.serviceDate = firstClaimServiceDate();
    }
    recalculateClaimSummary();
    if (normalizeInsuranceCovered(row.insurance_covered) === 'no') {
      $q.notify({
        type: 'warning',
        message: `Medicine section ${index + 1} is not covered by insurance. It is highlighted in red and must be changed or removed before saving.`,
        position: 'top',
      });
    }
    return;
  }
}

function validateCoveredMedicinesOrThrow(source) {
  const bad = [];
  asMedicineList(source).forEach((m, index) => {
    if (isMedicineNotCovered(m)) bad.push(index + 1);
  });
  if (bad.length) {
    throw new Error(`Medicine not covered by insurance. Change or remove medicine section(s): ${bad.join(', ')}`);
  }
}

function parsePrescriptionUnparsed(text) {
  const parsed = parseUnparsedPrescription(text);
  if (!parsed?.ready && !parsed?.dose) return null;
  return parsed;
}

function buildUnparsedFromPrescription(prescription, { commitDuration = true } = {}) {
  const dose = String(prescription?.dose || '').trim();
  const frequency = String(prescription?.frequency || '').trim();
  const duration = commitDuration
    ? normalizeDuration(prescription?.duration, { commit: true })
    : String(prescription?.duration || '').trim();
  if (!dose && !frequency && !duration) return '';
  if (!frequency) return dose;
  if (!duration) return `${dose}, ${frequency}`;
  return `${dose}, ${frequency} X ${duration}`;
}

function syncPrescriptionUnparsed(med) {
  if (!med) return;
  if (!med.prescription || typeof med.prescription !== 'object') {
    med.prescription = { dose: '', frequency: '', duration: '', unparsed: '' };
  }
  med.prescription.dose = normalizeDose(med.prescription.dose);
  med.prescription.duration = normalizeDuration(med.prescription.duration, { commit: true });
  const dose = String(med.prescription.dose || '').trim();
  const frequency = String(med.prescription.frequency || '').trim();
  const duration = String(med.prescription.duration || '').trim();
  // Tricky ClaimIT lines keep Unparsed when the check fields are blank.
  if (!dose && !frequency && !duration) return;
  med.prescription.unparsed = buildUnparsedFromPrescription(med.prescription, { commitDuration: true });
}

/** While typing duration: only append “days” after a trailing space (or already has a unit). */
function onDurationInput(med) {
  if (!med) return;
  if (!med.prescription || typeof med.prescription !== 'object') {
    med.prescription = { dose: '', frequency: '', duration: '', unparsed: '' };
  }
  const raw = String(med.prescription.duration || '');
  // Space after number(s) → append days now
  if (/^\s*\d+(?:\.\d+)?\s+$/.test(raw)) {
    med.prescription.duration = normalizeDuration(raw, { commit: true });
  }
  const dose = String(med.prescription.dose || '').trim();
  const frequency = String(med.prescription.frequency || '').trim();
  const duration = String(med.prescription.duration || '').trim();
  if (!dose && !frequency && !duration) return;
  med.prescription.unparsed = buildUnparsedFromPrescription(med.prescription, { commitDuration: false });
}

/** Tab / blur / leave field → finalize “N days”. */
function onDurationCommit(med) {
  syncPrescriptionUnparsed(med);
}

function normalizeDose(value) {
  const raw = String(value || '').trim();
  if (!raw) return '';
  const compact = raw.replace(/\s+/g, ' ');
  const match = compact.match(/^(\d+(?:\.\d+)?)\s*([A-Za-z][A-Za-z0-9\/%.-]*)$/);
  if (!match) return compact.toUpperCase();
  const amount = match[1];
  const unit = match[2].toUpperCase();
  return `${amount} ${unit}`;
}

function normalizeDuration(value, { commit = false } = {}) {
  const raw = String(value || '');
  if (!raw.trim()) return '';
  const endsWithSpaceAfterNumber = /^\s*\d+(?:\.\d+)?\s+$/.test(raw);
  const compact = raw.trim().replace(/\s+/g, ' ');
  const numberOnly = compact.match(/^(\d+(?:\.\d+)?)$/);
  if (numberOnly) {
    if (commit || endsWithSpaceAfterNumber) {
      return `${numberOnly[1]} days`;
    }
    // Still typing digits (e.g. "2" before "20") — do not append days yet
    return numberOnly[1];
  }
  const dayBased = compact.match(/^(\d+(?:\.\d+)?)\s*day(?:s)?$/i);
  if (dayBased) return `${dayBased[1]} days`;
  return compact;
}

function medicineRowHasData(med) {
  return Boolean(
    String(med?.medicineCode || '').trim()
    || String(med?.dispensedQty || '').trim()
    || String(med?.serviceDate || '').trim()
    || String(med?.prescription?.dose || '').trim()
    || String(med?.prescription?.frequency || '').trim()
    || String(med?.prescription?.duration || '').trim()
    || String(med?.prescription?.unparsed || '').trim()
  );
}

function validateMedicineFields(medicines) {
  /** Returns list of { section, missing: string[] } for incomplete drug rows. */
  const problems = [];
  (medicines || []).forEach((med, index) => {
    if (!medicineRowHasData(med)) return;
    const dose = normalizeDose(med?.prescription?.dose);
    if (med?.prescription && typeof med.prescription === 'object' && dose) {
      med.prescription.dose = dose;
    }
    if (med?.prescription && typeof med.prescription === 'object') {
      med.prescription.duration = normalizeDuration(med.prescription.duration, { commit: true });
    }
    const missing = [];
    if (!String(med?.medicineCode || '').trim()) missing.push('medicine code');
    if (!String(med?.dispensedQty || '').trim()) missing.push('quantity');
    if (!String(med?.serviceDate || '').trim()) missing.push('date');
    if (!prescriptionReadyForFinalize(med?.prescription)) missing.push('unparsed prescription');
    if (missing.length) problems.push({ section: index + 1, missing });
  });
  return problems;
}

/** @deprecated use validateMedicineFields — kept for callers that only need dose section indexes */
function validateMedicineDoses(medicines) {
  return validateMedicineFields(medicines)
    .filter((p) => p.missing.includes('dose'))
    .map((p) => p.section);
}

function formatMedicineFieldProblems(problems, action = 'saving') {
  if (!problems.length) return '';
  const parts = problems.map((p) => `section ${p.section} missing ${p.missing.join(', ')}`);
  return (
    `Cannot complete ${action}: drug fields incomplete. ${parts.join('; ')}. `
    + 'Fill medicine code, quantity, date, and the unparsed prescription. ClaimIT will report prescription format errors.'
  );
}

function assertMedicineFieldsOrThrow(medicines, action = 'saving') {
  const problems = validateMedicineFields(medicines);
  if (problems.length) {
    throw new Error(formatMedicineFieldProblems(problems, action));
  }
}

function validateDiagnosisGdrg(diagnoses) {
  const invalidSectionIndexes = [];
  (diagnoses || []).forEach((diag, index) => {
    const gdrgCode = String(diag?.gdrgCode || '').trim();
    const icd10 = String(diag?.icd10 || '').trim();
    const diagnosis = String(diag?.diagnosis || '').trim();
    const hasAnyDiagnosisData = Boolean(icd10 || diagnosis || gdrgCode);
    if (hasAnyDiagnosisData && !gdrgCode) invalidSectionIndexes.push(index + 1);
  });
  return invalidSectionIndexes;
}

function validateServiceDates(clean) {
  const missingMedicineDates = [];
  const missingInvestigationDates = [];
  const missingProcedureDates = [];

  (clean?.medicines || []).forEach((m, index) => {
    const serviceDate = String(m?.serviceDate || '').trim();
    const hasData = Boolean(
      String(m?.medicineCode || '').trim()
      || String(m?.dispensedQty || '').trim()
      || String(m?.prescription?.dose || '').trim()
      || String(m?.prescription?.frequency || '').trim()
      || String(m?.prescription?.duration || '').trim()
      || String(m?.prescription?.unparsed || '').trim()
    );
    if (hasData && !serviceDate) missingMedicineDates.push(index + 1);
  });

  (clean?.investigations || []).forEach((inv, index) => {
    const serviceDate = String(inv?.serviceDate || '').trim();
    const hasData = Boolean(String(inv?.gdrgCode || '').trim());
    if (hasData && !serviceDate) missingInvestigationDates.push(index + 1);
  });

  (clean?.procedures || []).forEach((proc, index) => {
    const serviceDate = String(proc?.serviceDate || '').trim();
    const hasData = Boolean(
      String(proc?.gdrgCode || '').trim()
      || String(proc?.description || '').trim()
      || String(proc?.icd10 || '').trim()
      || String(proc?.diagnosis || '').trim()
    );
    if (hasData && !serviceDate) missingProcedureDates.push(index + 1);
  });

  return { missingMedicineDates, missingInvestigationDates, missingProcedureDates };
}

function applyUnparsedPrescriptionFields(med) {
  if (!med) return;
  if (!med.prescription || typeof med.prescription !== 'object') {
    med.prescription = { dose: '', frequency: '', duration: '', unparsed: '' };
  }
  med.prescription = hydratePrescription(med.prescription);
  if (med.prescription.tricky) return;
  if (med.prescription.dose) med.prescription.dose = normalizeDose(med.prescription.dose);
  if (med.prescription.duration) {
    med.prescription.duration = normalizeDuration(med.prescription.duration, { commit: true });
  }
}

async function resolveServiceNames() {
  const lookups = [];
  for (const diag of payload.diagnoses || []) {
    if (diag.icd10 && !diag._diagnosisName) {
      lookups.push(
        priceListAPI.searchIcd10(diag.icd10, 10)
          .then((res) => {
            const first = (res.data || []).find((x) => (x.icd10_code || '').toUpperCase() === String(diag.icd10).toUpperCase()) || (res.data || [])[0];
            if (first) {
              diag._diagnosisName = first.icd10_description || '';
              if (!diag.diagnosis) diag.diagnosis = first.icd10_description || '';
              const drgCodes = Array.isArray(first.drg_codes) ? first.drg_codes.filter(Boolean) : [];
              diag._drgOptions = drgCodes.map((code) => ({ label: code, value: code }));
              if (drgCodes.length === 1) {
                if (!diag.gdrgCode) diag.gdrgCode = drgCodes[0];
              }
              // Prefer full DRG list (with descriptions) from mapping API
              return priceListAPI.getDrgCodesFromIcd10(diag.icd10).then((drgRes) => {
                const items = drgRes.data || [];
                if (!items.length) return;
                const seen = new Set();
                diag._drgOptions = items
                  .map((d) => {
                    const code = String(d.drg_code || '').trim();
                    if (!code || seen.has(code)) return null;
                    seen.add(code);
                    const desc = String(d.drg_description || '').trim();
                    return { label: desc ? `${code} — ${desc}` : code, value: code, desc };
                  })
                  .filter(Boolean);
                if (diag._drgOptions.length === 1 && !diag.gdrgCode) {
                  diag.gdrgCode = diag._drgOptions[0].value;
                }
              }).catch(() => {});
            }
          })
          .catch(() => {})
      );
    }
  }
  for (const inv of payload.investigations || []) {
    if (inv._selectedOption && typeof inv._selectedOption === 'object') {
      inv._selectedOption = withServiceOptionLabel(inv._selectedOption);
    }
    if (inv.gdrgCode && !inv._serviceName) {
      lookups.push(
        priceListAPI.search(inv.gdrgCode, undefined, 'procedure')
          .then((res) => {
            const first = (res.data || [])[0];
            if (first) {
              inv._serviceName = first.service_name || first.item_name || '';
              inv._selectedOption = withServiceOptionLabel(first);
            }
          })
          .catch(() => {})
      );
    }
  }
  for (const proc of payload.procedures || []) {
    if (proc._selectedOption && typeof proc._selectedOption === 'object') {
      proc._selectedOption = withServiceOptionLabel(proc._selectedOption);
    }
    if (proc.gdrgCode && !proc._serviceName) {
      lookups.push(
        priceListAPI.search(proc.gdrgCode, undefined, 'procedure')
          .then((res) => {
            const first = (res.data || [])[0];
            if (first) {
              proc._serviceName = first.service_name || first.item_name || '';
              proc._selectedOption = withServiceOptionLabel(first);
            }
          })
          .catch(() => {})
      );
    }
  }
  for (const med of payload.medicines || []) {
    applyUnparsedPrescriptionFields(med);
    if (med.medicineCode) {
      lookups.push(
        priceListAPI.search(med.medicineCode, undefined, 'product')
          .then((res) => {
            const items = res.data || [];
            const code = String(med.medicineCode || '').trim();
            const match = items.find(
              (p) => String(p.medication_code || p.item_code || '').trim() === code
            ) || items[0];
            if (match) {
              if (!med._serviceName) med._serviceName = match.product_name || match.item_name || '';
              med.insurance_covered = match.insurance_covered || 'yes';
              if (!med._selectedOption) {
                med._selectedOption = withProductOptionLabel(match);
              } else {
                med._selectedOption = withProductOptionLabel(med._selectedOption);
              }
            } else {
              med.insurance_covered = med.insurance_covered || 'yes';
            }
          })
          .catch(() => {})
      );
    }
  }
  if (lookups.length) await Promise.all(lookups);
  recalculateClaimSummary();
}

function normalize(p) {
  const memberNo = p.memberNo || '';
  let ghanaCard = p.ghanaCard || '';
  let hin = p.hin || '';
  // If memberNo is still Ghana Card but hin already known, prefer showing converted state
  if (isGhanaCard(memberNo) && hin && !isGhanaCard(hin)) {
    ghanaCard = ghanaCard || normalizeGhanaCard(memberNo);
  }
  return {
    claimID: p.claimID || '',
    claimCheckCode: p.claimCheckCode || '',
    memberNo: memberNo,
    ghanaCard: ghanaCard,
    hin: hin,
    surname: p.surname || '',
    otherNames: p.otherNames || '',
    dateOfBirth: p.dateOfBirth || '',
    typeOfService: p.typeOfService || '',
    typeOfAttendance: p.typeOfAttendance || '',
    specialtyAttended: (() => {
      const s = String(p.specialtyAttended || '').trim().toUpperCase();
      return s === 'OPTH' ? 'OPHT' : (p.specialtyAttended || '');
    })(),
    diagnoses: Array.isArray(p.diagnoses) ? p.diagnoses : [],
    medicines: sortClaimMedicinesByDateAsc(Array.isArray(p.medicines) ? p.medicines : []),
    investigations: Array.isArray(p.investigations) ? p.investigations : [],
    procedures: Array.isArray(p.procedures) ? p.procedures : [],
    dateOfService: Array.isArray(p.dateOfService) ? p.dateOfService : [],
    preAuthorizationCodes: p.preAuthorizationCodes || '',
    physicianID: p.physicianID || '',
    cardSerialNo: p.cardSerialNo || '',
    gender: p.gender || '',
    hospitalRecNo: p.hospitalRecNo || '',
    isDependant: p.isDependant || '',
    isUnbundled: p.isUnbundled || '',
    includesPharmacy: p.includesPharmacy || '',
    serviceOutcome: p.serviceOutcome || '',
    principalGDRG: p.principalGDRG || '',
  };
}

async function revertToDraft() {
  if (status.value !== 'finalized') return;
  reverting.value = true;
  try {
    await claimsAPI.reopenGhimsImportItem(itemId.value);
    $q.notify({
      type: 'positive',
      message: 'Imported claim reverted to draft. You can now edit and save.',
      position: 'top',
    });
    await load();
  } catch (e) {
    $q.notify({
      type: 'negative',
      message: e.response?.data?.detail || e.message || 'Failed to revert imported claim',
      position: 'top',
    });
  } finally {
    reverting.value = false;
  }
}

// ─── Merge feature: related items + wizard ───────────────────────────
const relatedGhimsItems = ref([]);
const relatedGhimsItemsLoading = ref(false);
const batchSource = ref('');
const mergedIntoClaimClaimId = ref(null);

const isLocked = computed(() => status.value === 'finalized' || status.value === 'merged');

const showGhimsMergeWizard = ref(false);
const ghimsMergeSource = ref(null);
const ghimsMergePreview = ref(null);
const ghimsMergeLoading = ref(false);
const mergeKeepDatesFrom = ref('target');

function goToGhimsItem(id) {
  if (props.embedded) {
    itemId.value = Number(id);
    emit('item-changed', itemId.value);
    load();
    return;
  }
  $router.push({ path: `/claims/ghims-import/item/${id}` });
}

async function loadRelatedGhimsItems() {
  if (!itemId.value) return;
  relatedGhimsItemsLoading.value = true;
  try {
    const res = await claimsAPI.getGhimsRelatedItems(itemId.value);
    const pipeline = String(batchSource.value || '').trim().toLowerCase();
    relatedGhimsItems.value = (res.data || []).filter((it) => {
      const src = String(it.batch_source || '').trim().toLowerCase();
      if (!pipeline || !src) return true;
      if (pipeline === 'ghims_live') return src === 'ghims_live';
      return src !== 'ghims_live';
    });
  } catch {
    relatedGhimsItems.value = [];
  } finally {
    relatedGhimsItemsLoading.value = false;
  }
}

function openGhimsMergeWizard(sourceItem) {
  ghimsMergeSource.value = sourceItem;
  ghimsMergePreview.value = null;
  mergeKeepDatesFrom.value = 'target';
  showGhimsMergeWizard.value = true;
}

async function loadGhimsMergePreview() {
  if (!ghimsMergeSource.value) return;
  ghimsMergeLoading.value = true;
  try {
    const res = await claimsAPI.mergeGhimsItems(itemId.value, {
      source_item_id: ghimsMergeSource.value.id,
      keep_dates_from: mergeKeepDatesFrom.value,
      preview_only: true,
    });
    ghimsMergePreview.value = res.data;
  } catch (e) {
    $q.notify({
      type: 'negative',
      message: e.response?.data?.detail || e.message || 'Failed to preview merge',
      position: 'top',
    });
  } finally {
    ghimsMergeLoading.value = false;
  }
}

async function confirmGhimsMerge() {
  if (!ghimsMergeSource.value) return;
  ghimsMergeLoading.value = true;
  try {
    const res = await claimsAPI.mergeGhimsItems(itemId.value, {
      source_item_id: ghimsMergeSource.value.id,
      keep_dates_from: mergeKeepDatesFrom.value,
      preview_only: false,
    });
    showGhimsMergeWizard.value = false;
    const added = res.data?.items_added || {};
    const parts = [];
    if (added.diagnoses) parts.push(`${added.diagnoses} dx`);
    if (added.investigations) parts.push(`${added.investigations} inv`);
    if (added.medicines) parts.push(`${added.medicines} meds`);
    if (added.procedures) parts.push(`${added.procedures} procs`);
    $q.notify({
      type: 'positive',
      message: `Merge complete${parts.length ? ': +' + parts.join(', ') : ''}`,
      position: 'top',
    });
    await load();
    loadRelatedGhimsItems();
  } catch (e) {
    $q.notify({
      type: 'negative',
      message: e.response?.data?.detail || e.message || 'Merge failed',
      position: 'top',
    });
  } finally {
    ghimsMergeLoading.value = false;
  }
}

async function revertMerge() {
  if (status.value !== 'merged') return;
  const ok = await new Promise((resolve) => {
    $q.dialog({
      title: 'Revert merge',
      message: 'This will set this claim back to draft. The target claim will keep its merged data. Continue?',
      cancel: true,
      persistent: true,
    }).onOk(() => resolve(true)).onCancel(() => resolve(false));
  });
  if (!ok) return;
  reverting.value = true;
  try {
    await claimsAPI.revertGhimsMerge(itemId.value);
    $q.notify({
      type: 'positive',
      message: 'Merge reverted. Claim is now a draft.',
      position: 'top',
    });
    await load();
    loadRelatedGhimsItems();
  } catch (e) {
    $q.notify({
      type: 'negative',
      message: e.response?.data?.detail || e.message || 'Failed to revert merge',
      position: 'top',
    });
  } finally {
    reverting.value = false;
  }
}
// ─── End merge feature ───────────────────────────────────────────────

async function onConvertGhanaCardToHin() {
  if (isLocked.value) return;
  const ghanaCard = normalizeGhanaCard(payload.ghanaCard || payload.memberNo);
  if (!isGhanaCard(ghanaCard)) {
    $q.notify({
      type: 'warning',
      message: 'Member No is not a Ghana Card (expected GHA-xxxxxxxx-x)',
      position: 'top',
    });
    return;
  }
  convertingGhanaCard.value = true;
  try {
    const res = await claimsAPI.convertGhimsGhanaCardToHin(itemId.value, ghanaCard);
    const data = res.data || {};
    const hin = (data.hin || data.member_no || '').trim();
    if (!hin) {
      throw new Error(data.message || 'No HIN returned from NHIA');
    }
    payload.ghanaCard = data.ghana_card || ghanaCard;
    payload.hin = hin;
    payload.memberNo = hin;
    $q.notify({
      type: 'positive',
      message: 'Member No set to HIN. Ghana Card saved for CCC. Save the claim to keep this change.',
      position: 'top',
      timeout: 4500,
    });
  } catch (e) {
    $q.notify({
      type: 'negative',
      message: e.response?.data?.detail || e.message || 'Failed to convert Ghana Card to HIN',
      position: 'top',
    });
  } finally {
    convertingGhanaCard.value = false;
  }
}

function onAiPayloadUpdated(nextPayload) {
  if (!nextPayload || typeof nextPayload !== 'object') return;
  Object.assign(payload, normalize(nextPayload));
  syncGhimsServiceDateSnapshot();
}

async function onGetGhimsClaimCcc() {
  if (!canGetGhimsCcc.value) return;
  const confirmed = await confirmClaimGetCcc($q);
  if (!confirmed) return;

  fetchingClaimCcc.value = true;
  try {
    // HIN cannot generate CCC — use Ghana Card when present
    const memberNo = memberNoForCcc({
      memberNo: payload.memberNo,
      ghanaCard: payload.ghanaCard,
    });
    if (!memberNo) {
      $q.notify({
        type: 'warning',
        message: 'Enter an NHIA number or Ghana Card to fetch CCC (HIN cannot generate CCC)',
        position: 'top',
      });
      return;
    }
    const res = await claimsAPI.fetchGhimsImportCcc(itemId.value, memberNo);
    applyGhimsFetchCccToPayload(payload, res.data);
    skipServiceDateRebase = true;
    syncGhimsServiceDateSnapshot();
    skipServiceDateRebase = false;
    $q.notify({
      type: 'positive',
      message: `Claim check code updated to ${res.data.claim_check_code || res.data.ccc}. Save and finalize to keep changes.`,
      position: 'top',
    });
  } catch (error) {
    $q.notify({
      type: 'negative',
      message: error.response?.data?.detail || error.message || 'Failed to fetch CCC',
      position: 'top',
    });
  } finally {
    fetchingClaimCcc.value = false;
  }
}


function formatGhimsDate(val) {
  if (!val) return '';
  try {
    const d = new Date(val);
    if (Number.isNaN(d.getTime())) return String(val);
    return d.toLocaleString(undefined, { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric', hour: 'numeric', minute: '2-digit', second: '2-digit' });
  } catch {
    return String(val);
  }
}

const ghimsRecords = computed(() => ghimsCompare.value?.gaps?.records || ghimsCompare.value?.ghims?.emr_records || []);
const ghimsRecordFilter = ref('all');
const ghimsHighlightMissing = ref(false);

function recTitleKey(rec) {
  return String(rec?.title || 'Clinical record').trim().toLowerCase();
}

function isActiveRow(row, rec) {
  const state = String(row?.state || 'active');
  return state === 'active' && !rec?.cancelled;
}

function isMissingRx(rec, p) {
  return isActiveRow(p, rec) && !claimHasMedicine(p?.name);
}

function isMissingInv(rec, inv) {
  return isActiveRow(inv, rec) && !claimHasInvestigation(inv?.name || inv?.label);
}

function recHasMissing(rec) {
  if (rec?.cancelled) return false;
  for (const rx of rec.prescriptions || []) {
    if (isMissingRx(rec, rx)) return true;
  }
  for (const inv of rec.investigations || []) {
    if (isMissingInv(rec, inv)) return true;
  }
  return false;
}

function recMissingCount(rec) {
  let n = 0;
  for (const rx of rec.prescriptions || []) {
    if (isMissingRx(rec, rx)) n += 1;
  }
  for (const inv of rec.investigations || []) {
    if (isMissingInv(rec, inv)) n += 1;
  }
  return n;
}

const ghimsMissingCount = computed(() =>
  (ghimsRecords.value || []).reduce((sum, rec) => sum + recMissingCount(rec), 0)
);

const ghimsRecordSelectOptions = computed(() => {
  const seen = new Set();
  const titles = [];
  for (const rec of ghimsRecords.value || []) {
    const title = String(rec.title || 'Clinical record').trim() || 'Clinical record';
    const key = title.toLowerCase();
    if (seen.has(key)) continue;
    seen.add(key);
    const missing = (ghimsRecords.value || [])
      .filter((r) => recTitleKey(r) === key)
      .reduce((sum, r) => sum + recMissingCount(r), 0);
    titles.push({
      label: missing ? `${title} (${missing} missing)` : title,
      value: `title:${key}`,
    });
  }
  titles.sort((a, b) => a.label.localeCompare(b.label));
  const opts = [{ label: 'ALL RECORDS', value: 'all' }, ...titles];
  if (ghimsMissingCount.value) {
    opts.push({
      label: `Missing on claim (${ghimsMissingCount.value})`,
      value: 'missing',
    });
  }
  return opts;
});

const visibleGhimsRecords = computed(() => {
  const recs = ghimsRecords.value || [];
  const f = ghimsRecordFilter.value;
  if (f === 'missing') return recs.filter((rec) => recHasMissing(rec));
  if (String(f || '').startsWith('title:')) {
    const key = String(f).slice(6);
    return recs.filter((rec) => recTitleKey(rec) === key);
  }
  return recs;
});

function scrollToFirstMissingRow() {
  nextTick(() => {
    const el = document.querySelector('.ghims-compare-body tr.is-missing, .ghims-compare-body .is-missing-record');
    el?.scrollIntoView({ behavior: 'smooth', block: 'center' });
  });
}

function focusMissingOnClaim() {
  if (!ghimsMissingCount.value) return;
  ghimsHighlightMissing.value = true;
  ghimsRecordFilter.value = 'missing';
  scrollToFirstMissingRow();
}

watch(ghimsRecordFilter, (value) => {
  ghimsHighlightMissing.value = value === 'missing';
  if (value === 'missing') scrollToFirstMissingRow();
});

async function openGhimsLiveCompare() {
  ghimsCompareMinimized.value = false;
  ghimsCompareOpen.value = true;
  ghimsCompareLoading.value = true;
  ghimsCompareError.value = '';
  ghimsCompare.value = null;
  ghimsAddingKey.value = '';
  ghimsRecordFilter.value = 'all';
  ghimsHighlightMissing.value = false;
  try {
    const res = await claimsAPI.ghimsLiveCompareItem(itemId.value);
    ghimsCompare.value = res.data;
  } catch (e) {
    const detail = e?.response?.data?.detail;
    ghimsCompareError.value = typeof detail === 'string'
      ? detail
      : (e?.message || 'Failed to compare with GHIMS');
  } finally {
    ghimsCompareLoading.value = false;
  }
}

function ghimsNameKey(s) {
  return String(s || '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, ' ')
    .replace(/\b(tab|tabs|tablet|tablets|inj|injection|cap|caps|capsule|capsules|syrup|susp|mg|ml|g|iu)\b/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

function namesLikelySame(a, b) {
  const ka = ghimsNameKey(a);
  const kb = ghimsNameKey(b);
  if (!ka || !kb) return false;
  if (ka === kb) return true;
  if (ka.includes(kb) || kb.includes(ka)) return true;
  const ta = ka.split(' ').filter((t) => t.length > 2);
  const tb = new Set(kb.split(' ').filter((t) => t.length > 2));
  if (!ta.length || !tb.size) return false;
  const hit = ta.filter((t) => tb.has(t)).length;
  return hit >= Math.min(2, ta.length) && hit / ta.length >= 0.6;
}

function looksLikeGhimsId(s) {
  const t = String(s || '');
  return /RXXX/i.test(t) || /^E0\d{2}-/i.test(t) || /NHISW/i.test(t);
}

function scoreName(query, candidate) {
  const q = ghimsNameKey(query);
  const c = ghimsNameKey(candidate);
  if (!q || !c) return 0;
  if (q === c) return 100;
  if (c.startsWith(q) || q.startsWith(c)) return 80;
  if (c.includes(q) || q.includes(c)) return 60;
  const qt = q.split(' ').filter((t) => t.length > 2);
  const ct = new Set(c.split(' ').filter((t) => t.length > 2));
  if (!qt.length) return 0;
  const overlap = qt.filter((t) => ct.has(t)).length;
  return overlap ? (overlap / qt.length) * 50 : 0;
}

function claimHasMedicine(name) {
  return (payload.medicines || []).some((m) => namesLikelySame(name, m._serviceName || m.product_name || m.item_name || ''));
}

function claimHasInvestigation(name) {
  return (payload.investigations || []).some((inv) => {
    const named = namesLikelySame(name, inv._serviceName || inv.item_name || '');
    const codeMatch = !looksLikeGhimsId(inv.gdrgCode) && namesLikelySame(name, inv.gdrgCode);
    return named || codeMatch;
  });
}

function ghimsRowClass(row, rec, kind) {
  const missing = kind === 'rx' ? isMissingRx(rec, row) : kind === 'inv' ? isMissingInv(rec, row) : false;
  return {
    'is-cancelled': row?.state === 'cancelled' || row?.state === 'unavailable',
    'is-missing': ghimsHighlightMissing.value && missing,
  };
}

function ghimsRxKey(rec, p) {
  return `rx-${rec?.request_id}-${p?.drug_id}-${p?.no}`;
}
function ghimsInvKey(rec, inv) {
  return `inv-${rec?.request_id}-${inv?.lab_test_id || inv?.name}-${inv?.no}`;
}

async function searchAghimsPriceItem(name, fileType) {
  const q = String(name || '').trim();
  if (!q) return null;
  const queries = [q];
  const short = q.replace(/[()]/g, ' ').split(/\s+/).filter(Boolean).slice(0, 4).join(' ');
  if (short && short.toLowerCase() !== q.toLowerCase()) queries.push(short);
  let best = null;
  let bestScore = 0;
  for (const term of queries) {
    try {
      const res = await priceListAPI.search(term, undefined, fileType);
      for (const item of (res.data || [])) {
        const cand = fileType === 'product'
          ? (item.product_name || item.item_name || item.service_name || '')
          : (item.service_name || item.item_name || '');
        const sc = scoreName(q, cand);
        if (sc > bestScore) {
          bestScore = sc;
          best = item;
        }
      }
    } catch (_) { /* keep looking */ }
  }
  return bestScore >= 50 ? best : null;
}

async function addGhimsPrescription(rec, p) {
  if (!p?.name) return;
  if (p.state === 'cancelled' || rec?.cancelled) {
    $q.notify({ type: 'warning', message: `${p.name} was cancelled in GHIMS.`, position: 'top' });
    return;
  }
  if (claimHasMedicine(p.name)) {
    $q.notify({ type: 'info', message: `${p.name} is already on the claim.`, position: 'top' });
    return;
  }
  const key = ghimsRxKey(rec, p);
  ghimsAddingKey.value = key;
  try {
    const mapped = await searchAghimsPriceItem(p.name, 'product');
    const medicineCode = mapped?.medication_code || mapped?.item_code || '';
    if (looksLikeGhimsId(medicineCode)) {
      $q.notify({ type: 'warning', message: `Could not map ${p.name} to an NHIA medicine code. Pick it on the claim.`, position: 'top' });
    }
    payload.medicines.push({
      medicineCode: looksLikeGhimsId(medicineCode) ? '' : medicineCode,
      _serviceName: mapped?.product_name || mapped?.item_name || p.name,
      dispensedQty: '',
      serviceDate: String(rec?.date || firstClaimServiceDate() || '').slice(0, 10),
      insurance_covered: mapped?.insurance_covered || 'yes',
      _selectedOption: mapped ? withProductOptionLabel(mapped) : null,
      prescription: {
        dose: p.dose || '',
        frequency: p.frequency || '',
        duration: p.duration || '',
        unparsed: [p.dose, p.route, p.frequency, p.duration].filter(Boolean).join(' '),
      },
    });
    syncIncludesPharmacy();
    recalculateClaimSummary();
    if (mapped && !looksLikeGhimsId(medicineCode)) {
      $q.notify({ type: 'positive', message: `Added ${p.name} as ${medicineCode} (not saved yet).`, position: 'top' });
    } else {
      $q.notify({ type: 'warning', message: `Added ${p.name}. Pick the NHIA medicine code on the claim (not saved yet).`, position: 'top' });
    }
  } finally {
    ghimsAddingKey.value = '';
  }
}

async function addGhimsInvestigation(rec, inv) {
  const name = inv?.name || inv?.label;
  if (!name) return;
  if (inv.state === 'cancelled' || rec?.cancelled) {
    $q.notify({ type: 'warning', message: `${name} was cancelled in GHIMS.`, position: 'top' });
    return;
  }
  if (claimHasInvestigation(name)) {
    $q.notify({ type: 'info', message: `${name} is already on the claim.`, position: 'top' });
    return;
  }
  const key = ghimsInvKey(rec, inv);
  ghimsAddingKey.value = key;
  try {
    const mapped = await searchAghimsPriceItem(name, 'procedure');
    let gdrg = mapped?.g_drg_code || mapped?.item_code || '';
    if (looksLikeGhimsId(gdrg)) gdrg = '';
    payload.investigations.push({
      serviceDate: String(rec?.date || firstClaimServiceDate() || '').slice(0, 10),
      gdrgCode: gdrg,
      _serviceName: mapped?.service_name || mapped?.item_name || name,
      _selectedOption: mapped ? withServiceOptionLabel(mapped) : null,
    });
    recalculateClaimSummary();
    if (gdrg) {
      $q.notify({ type: 'positive', message: `Added ${name} as ${gdrg} (not saved yet).`, position: 'top' });
    } else {
      $q.notify({ type: 'warning', message: `Added ${name}. Pick the NHIA GDRG on the claim (not saved yet).`, position: 'top' });
    }
  } finally {
    ghimsAddingKey.value = '';
  }
}

async function load() {
  loading.value = true;
  try {
    const res = await claimsAPI.getGhimsImportItem(itemId.value);
    status.value = res.data.status || 'draft';
    applyVettingFromItem(res.data || {});
    flagComment.value = String(res.data.flag_comment || '').trim();
    Object.assign(payload, normalize(res.data.payload || {}));
    const ce = res.data.claimit_errors || {};
    claimitErrors.value = {
      messages: Array.isArray(ce.messages) ? ce.messages : [],
      by_section: { ...emptyClaimitBySection(), ...(ce.by_section || {}) },
    };
    reorderDiagnosesWithPrincipalFirst();
    await resolveServiceNames();
    const principalGdrg = String(payload.principalGDRG || '').trim();
    if (principalGdrg) {
      const matchProc = (payload.procedures || []).find(
        (p) => String(p.gdrgCode || '').trim() === principalGdrg
      );
      if (matchProc) matchProc.is_principal = true;
    }
    syncPrincipalFromProcedures();
    if (res.data.claim_summary) {
      applyClaimSummaryFromApi(res.data.claim_summary);
    } else {
      recalculateClaimSummary();
    }
    mergedIntoClaimClaimId.value = res.data.merged_into_claim_claim_id || null;
    batchSource.value = String(res.data.batch_source || '').trim();
  } catch (e) {
    $q.notify({ type: 'negative', message: e.response?.data?.detail || 'Failed to load imported claim' });
  } finally {
    skipServiceDateRebase = true;
    syncGhimsServiceDateSnapshot();
    skipServiceDateRebase = false;
    loading.value = false;
    loadRelatedGhimsItems();
    loadAuditTrail();
  }
}

async function saveAndFinalize() {
  saving.value = true;
  try {
    const clean = await buildGhimsSavePayload();
    await claimsAPI.updateGhimsImportItem(itemId.value, clean);
    if (status.value !== 'finalized') {
      await claimsAPI.finalizeGhimsImportItem(itemId.value);
    }
    $q.notify({ type: 'positive', message: 'Imported claim saved and finalized' });
    await load();
    if (props.embedded) emit('finalized', itemId.value);
  } catch (e) {
    $q.notify({ type: 'negative', message: e.response?.data?.detail || e.message || 'Failed to save and finalize imported claim' });
  } finally {
    saving.value = false;
  }
}

async function flagClaim() {
  saving.value = true;
  try {
    reorderDiagnosesWithPrincipalFirst();
    const clean = normalize(payload);
    validateCoveredMedicinesOrThrow(payload.medicines);
    const { missingMedicineDates, missingInvestigationDates, missingProcedureDates } = validateServiceDates(clean);
    if (missingMedicineDates.length) {
      throw new Error(`Medicine section(s) missing service date. Please enter date: ${missingMedicineDates.join(', ')}`);
    }
    if (missingInvestigationDates.length) {
      throw new Error(`Investigation section(s) missing service date. Please enter date: ${missingInvestigationDates.join(', ')}`);
    }
    if (missingProcedureDates.length) {
      throw new Error(`Procedure section(s) missing service date. Please enter date: ${missingProcedureDates.join(', ')}`);
    }
    const invalidDiagnosisSections = validateDiagnosisGdrg(clean.diagnoses || []);
    if (invalidDiagnosisSections.length) {
      throw new Error(`Diagnosis section(s) missing GDRG. Please enter GDRG before saving: ${invalidDiagnosisSections.join(', ')}`);
    }
    assertMedicineFieldsOrThrow(clean.medicines || [], 'flagging');
    (payload.medicines || []).forEach((m) => syncPrescriptionUnparsed(m));
    (clean.medicines || []).forEach((m) => applyUnparsedPrescriptionFields(m));
    clean.investigations = (clean.investigations || []).map(({ serviceDate, gdrgCode }) => ({ serviceDate, gdrgCode }));
    clean.procedures = (clean.procedures || []).map(({ serviceDate, gdrgCode, description, icd10, diagnosis }) => ({ serviceDate, gdrgCode, description, icd10, diagnosis }));
    clean.medicines = (clean.medicines || []).map((m) => ({
      medicineCode: m.medicineCode,
      dispensedQty: m.dispensedQty,
      serviceDate: m.serviceDate,
      prescription: {
        dose: m.prescription?.dose || '',
        frequency: m.prescription?.frequency || '',
        duration: normalizeDuration(m.prescription?.duration, { commit: true }),
        unparsed: m.prescription?.unparsed || '',
      },
    }));
    await claimsAPI.updateGhimsImportItem(itemId.value, clean);
    const comment = await new Promise((resolve) => {
      $q.dialog({
        title: 'Flag imported claim',
        message: 'Enter a short reason (required). This helps other staff understand why it was flagged.',
        prompt: {
          model: '',
          type: 'textarea',
          isValid: (val) => Boolean(String(val || '').trim()),
          autogrow: true,
        },
        cancel: true,
        persistent: true,
        ok: { label: 'Flag', color: 'negative' },
      })
        .onOk((val) => resolve(String(val || '').trim()))
        .onCancel(() => resolve(null))
        .onDismiss(() => resolve(null));
    });
    if (!comment) return;
    await claimsAPI.flagGhimsImportItem(itemId.value, comment);
    $q.notify({ type: 'positive', message: 'Imported claim flagged' });
    await load();
  } catch (e) {
    $q.notify({ type: 'negative', message: e.response?.data?.detail || e.message || 'Failed to flag imported claim' });
  } finally {
    saving.value = false;
  }
}

watch(
  () => (props.embedded ? props.embeddedItemId : route.params.itemId),
  async (newId) => {
    const id = Number(newId);
    if (!id) return;
    itemId.value = id;
    await load();
  },
  { immediate: true }
);

watch(
  () => payload.medicines.length,
  () => {
    syncIncludesPharmacy();
  },
  { immediate: true }
);

watch(
  () => payload.diagnoses.map((d) => d?.gdrgCode || ''),
  () => {
    if (principalDiagnosisIndex.value < 0) return;
    const row = payload.diagnoses[principalDiagnosisIndex.value];
    const nextPrincipal = row?.gdrgCode || '';
    const prevPrincipal = String(payload.principalGDRG || '');
    payload.principalGDRG = nextPrincipal;
    // Only auto-fill specialty when the principal GDRG itself changes — never on save/reorder noise
    if (String(nextPrincipal).trim() !== String(prevPrincipal).trim()) {
      syncSpecialtyFromPrincipalDiagnosis();
    }
  },
  { deep: true }
);
</script>

<style scoped>
.medicine-not-covered-section {
  margin: 0 -4px;
  padding: 8px 8px 4px;
  border-radius: 6px;
  background-color: rgba(244, 67, 54, 0.08);
  box-shadow: inset 0 0 0 1px rgba(244, 67, 54, 0.2);
}

.medicine-tricky-prescription-section {
  margin: 0 -4px;
  padding: 8px 8px 4px;
  border-radius: 6px;
  background-color: rgba(255, 193, 7, 0.12);
  box-shadow: inset 0 0 0 1px rgba(255, 160, 0, 0.35);
}

.service-outside-span-section {
  margin: 0 -4px;
  padding: 8px 8px 4px;
  border-radius: 6px;
  background-color: rgba(255, 193, 7, 0.1);
  box-shadow: inset 0 0 0 1px rgba(255, 193, 7, 0.28);
}

.revert-claim-fixed-bar {
  position: fixed;
  bottom: 0;
  left: 0;
  right: 0;
  background: var(--q-color-amber-2);
  border-top: 1px solid rgba(0, 0, 0, 0.12);
  z-index: 2000;
}

.q-page.revert-bar-visible,
.claim-edit-page.revert-bar-visible {
  padding-bottom: 64px;
}

.claim-edit-page:not(.claim-edit-page--embedded) {
  padding-left: 1.75rem;
  padding-right: 1.75rem;
}

.hms-page > form > .q-card,
.hms-page .q-form > .q-card {
  border-radius: var(--hms-radius-xl);
  border-color: var(--hms-border);
  background: var(--hms-panel-bg);
  margin-bottom: 1rem;
}

.claim-nav-controls {
  margin-left: 8px;
}

.claim-nav-position {
  min-width: 4.5rem;
  text-align: center;
}

.ghims-compare-card { min-height: 100%; }
.ghims-compare-section { border: 1px solid rgba(0,0,0,.08); border-radius: 10px; padding: 12px 14px; margin-bottom: 12px; }
.ghims-compare-list { margin: 6px 0 0; padding-left: 18px; }
.ghims-compare-list li { margin: 2px 0; }
.mono { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }

.claim-hero {
  position: sticky;
  top: calc(var(--hms-header-height, 56px) + 0.4rem);
  z-index: 40;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.9rem;
  margin-bottom: 1.05rem;
  padding: 1.05rem 1.2rem;
  border-radius: 1.25rem;
  background: var(--hms-glass-bg-strong, rgba(255, 255, 255, 0.96));
  border: 1px solid var(--hms-border-strong, rgba(0,0,0,.08));
  box-shadow: var(--hms-shadow-lg, 0 1px 2px rgba(0,0,0,.04)), var(--hms-shadow-inner, none);
  backdrop-filter: blur(18px) saturate(var(--hms-glass-saturate, 1));
}
.claim-hero__main {
  display: flex;
  align-items: center;
  gap: 0.9rem;
  min-width: 0;
  flex: 1;
}
.claim-hero__avatar {
  width: 3rem;
  height: 3rem;
  border-radius: 999px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  font-size: var(--hms-text-sm, 0.8rem);
  font-weight: 750;
  letter-spacing: 0.04em;
  color: var(--hms-accent, #2563eb);
  background: var(--hms-accent-muted, #dbeafe);
}
.claim-hero__name {
  margin: 0;
  font-size: var(--hms-text-xl, 1.25rem);
  font-weight: 750;
  letter-spacing: var(--hms-tracking-tight, -0.02em);
  line-height: var(--hms-leading-tight, 1.2);
  color: var(--hms-text-primary, #0f172a);
  text-transform: uppercase;
}
.claim-hero__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem 0.75rem;
  margin-top: 0.35rem;
  font-size: var(--hms-text-xs, 0.75rem);
  color: var(--hms-text-secondary, #475569);
}
.claim-hero__meta .mono {
  font-family: var(--hms-font-mono, ui-monospace, SFMono-Regular, Menlo, Consolas, monospace);
  font-variant-numeric: tabular-nums;
}
.claim-hero__age {
  font-weight: 700;
  color: var(--hms-text-primary, #0f172a);
  background: rgba(15, 23, 42, 0.06);
  border-radius: 999px;
  padding: 0.1rem 0.55rem;
}
.claim-hero__aside {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 6px;
}
.claim-hero__actions {
  display: flex;
  gap: 8px;
}
.claim-hero__badges {
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem;
  align-items: center;
  justify-content: flex-end;
}

.claim-edit-page--embedded {
  min-height: 0;
  padding: 1.1rem 1.25rem 1.75rem;
}
.claim-edit-page--embedded .claim-hero {
  top: 0;
}
.ghims-compare-shell {
  position: relative;
  display: flex;
  flex-direction: column;
  border-radius: 16px;
  overflow: hidden;
  box-shadow: 0 24px 60px rgba(15, 23, 42, 0.18);
}
.ghims-compare-shell.is-maximized {
  border-radius: 0;
}
.ghims-compare-shell.is-minimized {
  border-radius: 12px;
}
.ghims-compare-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
  padding: 18px 20px 12px;
  background: linear-gradient(180deg, #0f172a 0%, #1e293b 100%);
  color: #f8fafc;
  cursor: default;
  user-select: none;
}
.ghims-compare-window-actions {
  display: flex;
  align-items: center;
  gap: 2px;
  flex-shrink: 0;
}
.ghims-compare-window-actions .q-btn {
  color: #e2e8f0;
}
.ghims-compare-resize {
  position: absolute;
  z-index: 5;
}
.ghims-compare-resize--n,
.ghims-compare-resize--s {
  left: 10px;
  right: 10px;
  height: 8px;
  cursor: ns-resize;
}
.ghims-compare-resize--n { top: 0; }
.ghims-compare-resize--s { bottom: 0; }
.ghims-compare-resize--e,
.ghims-compare-resize--w {
  top: 10px;
  bottom: 10px;
  width: 8px;
  cursor: ew-resize;
}
.ghims-compare-resize--e { right: 0; }
.ghims-compare-resize--w { left: 0; }
.ghims-compare-resize--ne,
.ghims-compare-resize--nw,
.ghims-compare-resize--se,
.ghims-compare-resize--sw {
  width: 14px;
  height: 14px;
}
.ghims-compare-resize--ne { top: 0; right: 0; cursor: nesw-resize; }
.ghims-compare-resize--nw { top: 0; left: 0; cursor: nwse-resize; }
.ghims-compare-resize--se { bottom: 0; right: 0; cursor: nwse-resize; }
.ghims-compare-resize--sw { bottom: 0; left: 0; cursor: nesw-resize; }
.ghims-compare-kicker {
  font-size: 11px;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: #93c5fd;
  font-weight: 600;
}
.ghims-compare-title { font-size: 20px; font-weight: 650; margin-top: 2px; }
.ghims-compare-meta { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 8px; color: #cbd5e1; font-size: 13px; }
.ghims-chip { background: #f59e0b; color: #111827; border-radius: 999px; padding: 1px 8px; font-weight: 600; font-size: 12px; border: 0; }
.ghims-chip--warn { cursor: pointer; }
.ghims-chip--warn:hover { filter: brightness(1.08); }
.ghims-chip--active { box-shadow: 0 0 0 2px #fff, 0 0 0 4px #f59e0b; }
.ghims-record-picker {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  margin: -4px 0 14px;
  padding: 10px 12px;
  background: #e8f5e9;
  border: 1px solid #c8e6c9;
  border-radius: 8px;
}
.ghims-record-picker__label {
  font-weight: 700;
  color: #1b5e20;
  font-size: 13px;
}
.ghims-record-picker__select {
  min-width: 280px;
  flex: 1 1 240px;
  background: #fff;
  border-radius: 4px;
}
.ghims-record-picker__count {
  font-weight: 700;
  color: #1b5e20;
  min-width: 1.5rem;
  text-align: center;
}
.ghims-compare-tabs { border-bottom: 1px solid rgba(15,23,42,.08); }
.ghims-compare-body { overflow: auto; padding: 16px 20px 20px; background: #f8fafc; min-height: 0; flex: 1 1 auto; }
.ghims-record {
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  margin-bottom: 14px;
  overflow: hidden;
}
.ghims-record.is-missing-record {
  border-color: #f59e0b;
  box-shadow: 0 0 0 2px rgba(245, 158, 11, 0.25);
}
.ghims-record__bar {
  background: #e8f1fb;
  padding: 10px 14px;
  border-bottom: 1px solid #dbe7f5;
}
.ghims-record__title { font-weight: 700; color: #0f172a; }
.ghims-record__byline { color: #334155; font-size: 13px; margin-top: 2px; display: flex; gap: 16px; flex-wrap: wrap; }
.ghims-table { width: 100%; border-collapse: collapse; }
.ghims-table th, .ghims-table td { padding: 9px 12px; border-bottom: 1px solid #e5e7eb; vertical-align: top; font-size: 13.5px; }
.ghims-table tbody th { width: 240px; text-align: left; background: #f8fafc; color: #111827; font-weight: 600; }
.ghims-table tbody td { white-space: pre-wrap; color: #1e293b; }
.ghims-table--grid thead th { background: #0f172a; color: #fff; font-weight: 600; text-align: left; }
.ghims-table--grid td, .ghims-table--grid th { border: 1px solid #e2e8f0; }
.ghims-table-wrap { padding: 0 0 8px; }
.ghims-table-caption { font-weight: 700; padding: 10px 12px 6px; }
.ghims-table tr.is-cancelled td { color: #b91c1c; text-decoration: line-through; }
.ghims-table tr.is-missing td {
  background: #fff7ed;
  box-shadow: inset 3px 0 0 #f59e0b;
}
.ghims-row-actions { white-space: nowrap; }
.ghims-pill { font-size: 12px; font-weight: 600; }
.ghims-pill--cancel { color: #b91c1c; text-decoration: none; }
.ghims-pill--on { color: #047857; }
.claim-audit-changes {
  padding-left: 18px;
  font-size: 13px;
  line-height: 1.45;
}
.claim-audit-old { color: #b91c1c; text-decoration: line-through; }
.claim-audit-new { color: #047857; font-weight: 600; }
.gdrg-option {
  min-height: 0;
  padding-top: 4px;
  padding-bottom: 4px;
}
.gdrg-option-code {
  font-size: 13px;
  line-height: 1.2;
  font-weight: 600;
}
.gdrg-option-names {
  display: flex;
  flex-direction: column;
  gap: 0;
  margin-top: 1px;
  font-size: 11px;
  line-height: 1.15;
  white-space: normal;
  color: #64748b;
}
.gdrg-option-names span {
  display: block;
}
</style>

<style>
.ghims-compare-dialog .q-dialog__inner > div {
  max-width: calc(100vw - 16px) !important;
  max-height: calc(100vh - 16px) !important;
}
.ghims-compare-dialog .q-dialog__inner--maximized > div {
  max-width: 100% !important;
  max-height: 100% !important;
}
</style>
