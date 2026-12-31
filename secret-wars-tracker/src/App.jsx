import React, { useEffect, useMemo, useRef, useState } from 'react';
import { onAuthStateChanged } from 'firebase/auth';
import {
  arrayRemove,
  arrayUnion,
  collection,
  deleteDoc,
  deleteField,
  doc,
  getDocs,
  onSnapshot,
  query,
  serverTimestamp,
  setDoc,
  updateDoc,
  where,
  writeBatch
} from 'firebase/firestore';
import {
  ArrowDown,
  BookOpen,
  Check,
  CheckCheck,
  ChevronDown,
  ChevronRight,
  Copy,
  ExternalLink,
  Filter,
  LogIn,
  LogOut,
  MessageSquare,
  RotateCcw,
  Search,
  Settings2,
  ShieldCheck,
  Sparkles,
  Star,
  Trash2,
  Users,
  X
} from 'lucide-react';
import {
  auth,
  db,
  getStandaloneUrl,
  handleFirestoreError,
  isEmbeddedIframe,
  OperationType,
  signInWithGoogle,
  signOutUser
} from './firebase.js';
import {
  ALL_ISSUES,
  BANNERS,
  ISSUE_BY_ID,
  PHASES,
  READER_COLORS
} from './data/secretWarsData.js';

const DEFAULT_TRACKER_PREVIEW = {
  id: null,
  ownerId: null,
  ownerEmail: '',
  partnerEmail: '',
  title: 'Secret Wars (2015) Reading Club',
  reader1Name: 'Dad',
  reader1Color: 'blue',
  reader2Name: 'Son',
  reader2Color: 'emerald',
  reader1Done: [],
  reader2Done: [],
  essentialOverrides: {}
};

const COLOR_KEYS = Object.keys(READER_COLORS);
const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const ADD_2015_YEAR_SERIES = new Set(['Secret Wars', 'Armor Wars', 'Future Imperfect', 'Red Skull']);

function getSearchCopyText(issue) {
  const cleanSeries = issue.series.replace(/’/g, "'");
  const seriesWithYear = ADD_2015_YEAR_SERIES.has(cleanSeries)
    ? `${cleanSeries} (2015)`
    : cleanSeries;
  const issueStr = String(issue.issueNum).replace('½', '1/2');
  return `${seriesWithYear} #${issueStr}`;
}

async function copyTextToClipboard(text) {
  if (navigator.clipboard && window.isSecureContext) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch {
      // fall through to textarea fallback
    }
  }
  const textarea = document.createElement('textarea');
  textarea.value = text;
  textarea.setAttribute('readonly', '');
  textarea.style.position = 'fixed';
  textarea.style.opacity = '0';
  textarea.style.pointerEvents = 'none';
  document.body.appendChild(textarea);
  textarea.select();
  let ok = false;
  try {
    ok = document.execCommand('copy');
  } catch {
    ok = false;
  }
  document.body.removeChild(textarea);
  return ok;
}

function getBannerBadgeClass(banner) {
  switch (banner) {
    case 'Main':
      return 'bg-rose-500/20 text-rose-300 border border-rose-500/40 font-semibold';
    case 'Prelude':
      return 'bg-slate-700/70 text-slate-200 border border-slate-600/80';
    case 'Last Days':
      return 'bg-orange-500/15 text-orange-300 border border-orange-500/35';
    case 'Battleworld':
      return 'bg-indigo-500/20 text-indigo-300 border border-indigo-500/40';
    case 'Warzones!':
      return 'bg-amber-500/15 text-amber-300 border border-amber-500/35';
    case 'Special':
      return 'bg-fuchsia-500/15 text-fuchsia-300 border border-fuchsia-500/35';
    default:
      return 'bg-slate-800 text-slate-300 border border-slate-700';
  }
}

function ToggleSwitch({ checked, onChange, label, icon }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      onClick={onChange}
      className="inline-flex items-center gap-2 cursor-pointer select-none group"
    >
      <span
        className={`relative inline-flex h-5 w-9 shrink-0 items-center rounded-full border transition-colors ${
          checked
            ? 'bg-rose-500 border-rose-400'
            : 'bg-slate-800 border-slate-700 group-hover:border-slate-500'
        }`}
      >
        <span
          className={`inline-block h-3.5 w-3.5 rounded-full bg-white shadow transition-transform ${
            checked ? 'translate-x-4' : 'translate-x-0.5'
          }`}
        />
      </span>
      <span className="text-xs font-medium text-slate-200 inline-flex items-center gap-1">
        {icon}
        {label}
      </span>
    </button>
  );
}

export default function App() {
  const [user, setUser] = useState(null);
  const [authReady, setAuthReady] = useState(false);
  const [authError, setAuthError] = useState('');
  const [showOpenBrowserLink, setShowOpenBrowserLink] = useState(false);

  const [ownedTrackers, setOwnedTrackers] = useState([]);
  const [sharedTrackers, setSharedTrackers] = useState([]);
  const [selectedTrackerId, setSelectedTrackerId] = useState(null);
  const [ownedNotes, setOwnedNotes] = useState([]);
  const [sharedNotes, setSharedNotes] = useState([]);

  const [essentialsOnly, setEssentialsOnly] = useState(false);
  const [includePrelude, setIncludePrelude] = useState(true);
  const [hideDone, setHideDone] = useState(false);
  const [bannerFilter, setBannerFilter] = useState('All');
  const [searchQuery, setSearchQuery] = useState('');
  const [readerView, setReaderView] = useState('both'); // 'both' | 'reader1' | 'reader2'
  const [collapsedPhases, setCollapsedPhases] = useState(() => new Set());
  const [mobileFiltersOpen, setMobileFiltersOpen] = useState(false);

  const [settingsOpen, setSettingsOpen] = useState(false);
  const [noteModalIssue, setNoteModalIssue] = useState(null);
  const [savingNotice, setSavingNotice] = useState('');
  const [appError, setAppError] = useState('');
  const [copiedIssueId, setCopiedIssueId] = useState(null);
  const [copyToast, setCopyToast] = useState('');

  // Settings form state
  const [formTitle, setFormTitle] = useState('');
  const [formR1Name, setFormR1Name] = useState('');
  const [formR1Color, setFormR1Color] = useState('blue');
  const [formR2Name, setFormR2Name] = useState('');
  const [formR2Color, setFormR2Color] = useState('emerald');
  const [formPartnerEmail, setFormPartnerEmail] = useState('');
  const [settingsSaving, setSettingsSaving] = useState(false);
  const [settingsFeedback, setSettingsFeedback] = useState('');

  // Note modal state
  const [noteSlot, setNoteSlot] = useState('reader1');
  const [noteRating, setNoteRating] = useState(0);
  const [noteComment, setNoteComment] = useState('');
  const [noteSaving, setNoteSaving] = useState(false);

  const creatingTrackerRef = useRef(null);
  const copyTimerRef = useRef(null);

  // Combine owned + shared trackers without duplicates
  const allTrackers = useMemo(() => {
    const map = new Map();
    for (const t of sharedTrackers) map.set(t.id, t);
    for (const t of ownedTrackers) map.set(t.id, t);
    return Array.from(map.values());
  }, [ownedTrackers, sharedTrackers]);

  const activeTracker = useMemo(() => {
    if (allTrackers.length === 0) return DEFAULT_TRACKER_PREVIEW;
    if (selectedTrackerId) {
      const found = allTrackers.find((t) => t.id === selectedTrackerId);
      if (found) return found;
    }
    return allTrackers[0];
  }, [allTrackers, selectedTrackerId]);

  const isOwner = Boolean(user && activeTracker.id && activeTracker.ownerId === user.uid);
  const isPartner = Boolean(
    user &&
      activeTracker.id &&
      !isOwner &&
      activeTracker.partnerEmail &&
      user.email &&
      activeTracker.partnerEmail === user.email.toLowerCase()
  );

  // Combine notes for the active tracker
  const notesByIssue = useMemo(() => {
    const map = new Map();
    if (!activeTracker.id) return map;
    const dedup = new Map();
    for (const n of sharedNotes) dedup.set(n.id, n);
    for (const n of ownedNotes) dedup.set(n.id, n);
    for (const note of dedup.values()) {
      if (note.trackerId !== activeTracker.id) continue;
      const list = map.get(note.issueId) || [];
      list.push(note);
      map.set(note.issueId, list);
    }
    return map;
  }, [ownedNotes, sharedNotes, activeTracker.id]);

  // Auth listener & scoped Firestore subscriptions
  useEffect(() => {
    let unsubOwnedTrackers = null;
    let unsubSharedTrackers = null;
    let unsubOwnedNotes = null;
    let unsubSharedNotes = null;

    const cleanupSubs = () => {
      unsubOwnedTrackers?.();
      unsubSharedTrackers?.();
      unsubOwnedNotes?.();
      unsubSharedNotes?.();
      unsubOwnedTrackers = null;
      unsubSharedTrackers = null;
      unsubOwnedNotes = null;
      unsubSharedNotes = null;
    };

    const unsubAuth = onAuthStateChanged(auth, (currentUser) => {
      cleanupSubs();
      setUser(currentUser);
      setAuthReady(true);

      if (!currentUser) {
        setOwnedTrackers([]);
        setSharedTrackers([]);
        setOwnedNotes([]);
        setSharedNotes([]);
        setSelectedTrackerId(null);
        return;
      }

      const lowerEmail = (currentUser.email || '').toLowerCase();

      unsubOwnedTrackers = onSnapshot(
        query(collection(db, 'trackers'), where('ownerId', '==', currentUser.uid)),
        (snap) => {
          setOwnedTrackers(snap.docs.map((d) => ({ id: d.id, ...d.data() })));
        },
        (err) => {
          setAppError('Could not load your tracker. Please reload or sign in again.');
          try {
            handleFirestoreError(err, OperationType.LIST, 'trackers');
          } catch {
            // logged cleanly
          }
        }
      );

      unsubOwnedNotes = onSnapshot(
        query(collection(db, 'issueNotes'), where('ownerId', '==', currentUser.uid)),
        (snap) => {
          setOwnedNotes(snap.docs.map((d) => ({ id: d.id, ...d.data() })));
        },
        (err) => {
          try {
            handleFirestoreError(err, OperationType.LIST, 'issueNotes');
          } catch {
            // logged cleanly
          }
        }
      );

      if (lowerEmail && currentUser.emailVerified) {
        unsubSharedTrackers = onSnapshot(
          query(collection(db, 'trackers'), where('partnerEmail', '==', lowerEmail)),
          (snap) => {
            setSharedTrackers(snap.docs.map((d) => ({ id: d.id, ...d.data() })));
          },
          (err) => {
            try {
              handleFirestoreError(err, OperationType.LIST, 'trackers');
            } catch {
              // logged cleanly
            }
          }
        );

        unsubSharedNotes = onSnapshot(
          query(collection(db, 'issueNotes'), where('partnerEmail', '==', lowerEmail)),
          (snap) => {
            setSharedNotes(snap.docs.map((d) => ({ id: d.id, ...d.data() })));
          },
          (err) => {
            try {
              handleFirestoreError(err, OperationType.LIST, 'issueNotes');
            } catch {
              // logged cleanly
            }
          }
        );
      }
    });

    return () => {
      cleanupSubs();
      unsubAuth();
    };
  }, []);

  // Flash save notice briefly
  function flashNotice(text) {
    setSavingNotice(text);
    setTimeout(() => {
      setSavingNotice((prev) => (prev === text ? '' : prev));
    }, 2200);
  }

  async function handleSignIn() {
    setAuthError('');
    setShowOpenBrowserLink(false);
    if (isEmbeddedIframe()) {
      setShowOpenBrowserLink(true);
    }
    try {
      const signedInUser = await signInWithGoogle();
      return signedInUser;
    } catch (err) {
      const code = err?.code || '';
      if (
        code === 'auth/popup-blocked' ||
        code === 'auth/popup-closed-by-user' ||
        code === 'auth/cancelled-popup-request' ||
        code === 'auth/unauthorized-domain'
      ) {
        setShowOpenBrowserLink(true);
        setAuthError(
          code === 'auth/unauthorized-domain'
            ? 'Sign-in domain is still propagating or blocked in this preview. Open directly in a browser tab and reload.'
            : 'Sign-in popup was blocked or closed. Try again or open the app in a new browser tab.'
        );
      } else {
        setAuthError(err?.message || 'Sign-in failed. Please try again.');
      }
      return null;
    }
  }

  // Ensures a signed-in user AND an existing tracker document before mutating
  async function ensureSignedInTracker() {
    let currentUser = auth.currentUser;
    if (!currentUser) {
      currentUser = await handleSignIn();
      if (!currentUser) return null;
    }

    if (activeTracker.id) {
      return { user: currentUser, tracker: activeTracker };
    }

    // Check Firestore directly in case snapshots are still arriving right after sign-in
    const lowerEmail = (currentUser.email || '').toLowerCase();
    try {
      const ownedSnap = await getDocs(
        query(collection(db, 'trackers'), where('ownerId', '==', currentUser.uid))
      );
      if (!ownedSnap.empty) {
        const existing = { id: ownedSnap.docs[0].id, ...ownedSnap.docs[0].data() };
        setSelectedTrackerId(existing.id);
        return { user: currentUser, tracker: existing };
      }

      if (lowerEmail && currentUser.emailVerified) {
        const sharedSnap = await getDocs(
          query(collection(db, 'trackers'), where('partnerEmail', '==', lowerEmail))
        );
        if (!sharedSnap.empty) {
          const existing = { id: sharedSnap.docs[0].id, ...sharedSnap.docs[0].data() };
          setSelectedTrackerId(existing.id);
          return { user: currentUser, tracker: existing };
        }
      }
    } catch (err) {
      handleFirestoreError(err, OperationType.LIST, 'trackers');
    }

    // Create a brand new shared family tracker owned by currentUser
    if (!creatingTrackerRef.current) {
      creatingTrackerRef.current = (async () => {
        const trackerId = `tracker-${currentUser.uid}`;
        const newDoc = {
          ownerId: currentUser.uid,
          ownerEmail: lowerEmail,
          partnerEmail: '',
          title: 'Secret Wars (2015) Reading Club',
          reader1Name: currentUser.displayName?.split(' ')[0]?.slice(0, 30) || 'Dad',
          reader1Color: 'blue',
          reader2Name: 'Son',
          reader2Color: 'emerald',
          reader1Done: [],
          reader2Done: [],
          essentialOverrides: {},
          createdAt: serverTimestamp(),
          updatedAt: serverTimestamp()
        };
        try {
          await setDoc(doc(db, 'trackers', trackerId), newDoc);
        } catch (err) {
          handleFirestoreError(err, OperationType.CREATE, `trackers/${trackerId}`);
        }
        setSelectedTrackerId(trackerId);
        return { id: trackerId, ...newDoc };
      })().finally(() => {
        creatingTrackerRef.current = null;
      });
    }

    const created = await creatingTrackerRef.current;
    return { user: currentUser, tracker: created };
  }

  // Reader done sets & essentials helpers
  const r1DoneSet = useMemo(
    () => new Set(Array.isArray(activeTracker.reader1Done) ? activeTracker.reader1Done : []),
    [activeTracker.reader1Done]
  );
  const r2DoneSet = useMemo(
    () => new Set(Array.isArray(activeTracker.reader2Done) ? activeTracker.reader2Done : []),
    [activeTracker.reader2Done]
  );
  const essentialOverrides = activeTracker.essentialOverrides || {};

  function isEssential(issue) {
    if (Object.prototype.hasOwnProperty.call(essentialOverrides, issue.id)) {
      return Boolean(essentialOverrides[issue.id]);
    }
    return issue.defaultEssential;
  }

  // Mutations
  async function handleToggleDone(issueId, slot) {
    setAppError('');
    try {
      const ctx = await ensureSignedInTracker();
      if (!ctx) return;
      const { user: currentUser, tracker } = ctx;
      const trackerIsOwner = tracker.ownerId === currentUser.uid;
      if (slot === 'reader1' && !trackerIsOwner) {
        setAppError(`Only ${tracker.reader1Name} can update ${tracker.reader1Name}’s checkmarks.`);
        return;
      }

      const field = slot === 'reader1' ? 'reader1Done' : 'reader2Done';
      const currentList = Array.isArray(tracker[field]) ? tracker[field] : [];
      const alreadyDone = currentList.includes(issueId);

      await updateDoc(doc(db, 'trackers', tracker.id), {
        [field]: alreadyDone ? arrayRemove(issueId) : arrayUnion(issueId),
        updatedAt: serverTimestamp()
      });
      flashNotice('Saved');
    } catch (err) {
      setAppError('Could not save checkmark. Please try again.');
      try {
        handleFirestoreError(err, OperationType.UPDATE, `trackers/${activeTracker.id}`);
      } catch {
        // logged
      }
    }
  }

  async function handleToggleEssential(issue) {
    setAppError('');
    try {
      const ctx = await ensureSignedInTracker();
      if (!ctx) return;
      const { tracker } = ctx;
      const overrides = tracker.essentialOverrides || {};
      const currentVal = Object.prototype.hasOwnProperty.call(overrides, issue.id)
        ? Boolean(overrides[issue.id])
        : issue.defaultEssential;
      const nextVal = !currentVal;

      const updatePayload = { updatedAt: serverTimestamp() };
      if (nextVal === issue.defaultEssential) {
        updatePayload[`essentialOverrides.${issue.id}`] = deleteField();
      } else {
        updatePayload[`essentialOverrides.${issue.id}`] = nextVal;
      }

      await updateDoc(doc(db, 'trackers', tracker.id), updatePayload);
      flashNotice(nextVal ? 'Added to Essentials' : 'Removed from Essentials');
    } catch (err) {
      setAppError('Could not update essentials list.');
      try {
        handleFirestoreError(err, OperationType.UPDATE, `trackers/${activeTracker.id}`);
      } catch {
        // logged
      }
    }
  }

  async function handleResetEssentials() {
    setAppError('');
    if (!activeTracker.id) return;
    try {
      await updateDoc(doc(db, 'trackers', activeTracker.id), {
        essentialOverrides: {},
        updatedAt: serverTimestamp()
      });
      flashNotice('Restored default essentials');
    } catch (err) {
      setAppError('Could not reset essentials.');
      try {
        handleFirestoreError(err, OperationType.UPDATE, `trackers/${activeTracker.id}`);
      } catch {
        // logged
      }
    }
  }

  async function handleBulkPhase(phase, slot, markDone) {
    setAppError('');
    try {
      const ctx = await ensureSignedInTracker();
      if (!ctx) return;
      const { user: currentUser, tracker } = ctx;
      const trackerIsOwner = tracker.ownerId === currentUser.uid;
      if (slot === 'reader1' && !trackerIsOwner) return;

      const scopedIds = phase.issueIds.filter((id) => {
        const issue = ISSUE_BY_ID.get(id);
        return !essentialsOnly || isEssential(issue);
      });
      if (scopedIds.length === 0) return;

      const field = slot === 'reader1' ? 'reader1Done' : 'reader2Done';
      await updateDoc(doc(db, 'trackers', tracker.id), {
        [field]: markDone ? arrayUnion(...scopedIds) : arrayRemove(...scopedIds),
        updatedAt: serverTimestamp()
      });
      flashNotice(markDone ? 'Marked phase complete' : 'Cleared phase');
    } catch (err) {
      setAppError('Could not update phase.');
      try {
        handleFirestoreError(err, OperationType.UPDATE, `trackers/${activeTracker.id}`);
      } catch {
        // logged
      }
    }
  }

  // Open family settings modal
  async function openSettingsModal() {
    setSettingsFeedback('');
    const ctx = await ensureSignedInTracker();
    if (!ctx) return;
    const t = ctx.tracker;
    setFormTitle(t.title || 'Secret Wars (2015) Reading Club');
    setFormR1Name(t.reader1Name || 'Dad');
    setFormR1Color(t.reader1Color || 'blue');
    setFormR2Name(t.reader2Name || 'Son');
    setFormR2Color(t.reader2Color || 'emerald');
    setFormPartnerEmail(t.partnerEmail || '');
    setSettingsOpen(true);
  }

  async function handleSaveSettings(e) {
    e.preventDefault();
    if (!activeTracker.id || !user) return;
    setSettingsFeedback('');
    setSettingsSaving(true);

    try {
      const cleanR2Name = formR2Name.trim().slice(0, 30);
      if (!cleanR2Name) {
        setSettingsFeedback('Please enter a name for Reader 2.');
        setSettingsSaving(false);
        return;
      }

      if (isOwner) {
        const cleanTitle = formTitle.trim().slice(0, 80);
        const cleanR1Name = formR1Name.trim().slice(0, 30);
        const cleanPartner = formPartnerEmail.trim().toLowerCase();

        if (!cleanTitle || !cleanR1Name) {
          setSettingsFeedback('Please fill in the tracker title and both reader names.');
          setSettingsSaving(false);
          return;
        }
        if (cleanPartner && !EMAIL_REGEX.test(cleanPartner)) {
          setSettingsFeedback('Please enter a valid Google email address for Reader 2, or leave it blank.');
          setSettingsSaving(false);
          return;
        }
        if (cleanPartner && cleanPartner === (activeTracker.ownerEmail || '').toLowerCase()) {
          setSettingsFeedback('Reader 2’s email must be different from your own email (or leave blank to track both on one account).');
          setSettingsSaving(false);
          return;
        }

        const partnerChanged = cleanPartner !== (activeTracker.partnerEmail || '');
        const batch = writeBatch(db);
        batch.update(doc(db, 'trackers', activeTracker.id), {
          title: cleanTitle,
          reader1Name: cleanR1Name,
          reader1Color: COLOR_KEYS.includes(formR1Color) ? formR1Color : 'blue',
          reader2Name: cleanR2Name,
          reader2Color: COLOR_KEYS.includes(formR2Color) ? formR2Color : 'emerald',
          partnerEmail: cleanPartner,
          updatedAt: serverTimestamp()
        });

        // Keep partnerEmail synced on existing notes belonging to this tracker
        if (partnerChanged) {
          const trackerNotes = ownedNotes.filter((n) => n.trackerId === activeTracker.id);
          for (const note of trackerNotes) {
            batch.update(doc(db, 'issueNotes', note.id), {
              partnerEmail: cleanPartner,
              updatedAt: serverTimestamp()
            });
          }
        }

        await batch.commit();
        flashNotice('Family settings saved');
        setSettingsOpen(false);
      } else if (isPartner) {
        await updateDoc(doc(db, 'trackers', activeTracker.id), {
          reader2Name: cleanR2Name,
          reader2Color: COLOR_KEYS.includes(formR2Color) ? formR2Color : 'emerald',
          updatedAt: serverTimestamp()
        });
        flashNotice('Profile updated');
        setSettingsOpen(false);
      }
    } catch (err) {
      setSettingsFeedback('Could not save settings. Please try again.');
      try {
        handleFirestoreError(err, OperationType.UPDATE, `trackers/${activeTracker.id}`);
      } catch {
        // logged
      }
    } finally {
      setSettingsSaving(false);
    }
  }

  // Open note modal for a comic
  async function openNoteModal(issue) {
    const ctx = await ensureSignedInTracker();
    if (!ctx) return;
    const { user: currentUser, tracker } = ctx;
    const defaultSlot = tracker.ownerId === currentUser.uid ? (readerView === 'reader2' ? 'reader2' : 'reader1') : 'reader2';
    setNoteSlot(defaultSlot);
    const existingList = notesByIssue.get(issue.id) || [];
    const existing = existingList.find((n) => n.readerSlot === defaultSlot);
    setNoteRating(existing?.rating || 0);
    setNoteComment(existing?.comment || '');
    setNoteModalIssue(issue);
  }

  function switchNoteSlot(slot) {
    setNoteSlot(slot);
    if (!noteModalIssue) return;
    const existingList = notesByIssue.get(noteModalIssue.id) || [];
    const existing = existingList.find((n) => n.readerSlot === slot);
    setNoteRating(existing?.rating || 0);
    setNoteComment(existing?.comment || '');
  }

  async function handleSaveNote(e) {
    e.preventDefault();
    if (!noteModalIssue || !activeTracker.id || !user) return;
    const trimmed = noteComment.trim().slice(0, 500);
    if (!trimmed && noteRating === 0) return;

    setNoteSaving(true);
    const noteId = `${activeTracker.id}__${noteModalIssue.id}__${noteSlot}`;
    try {
      const existing = (notesByIssue.get(noteModalIssue.id) || []).find(
        (n) => n.readerSlot === noteSlot
      );
      if (existing) {
        await updateDoc(doc(db, 'issueNotes', noteId), {
          rating: noteRating,
          comment: trimmed,
          updatedAt: serverTimestamp()
        });
      } else {
        await setDoc(doc(db, 'issueNotes', noteId), {
          trackerId: activeTracker.id,
          ownerId: activeTracker.ownerId,
          partnerEmail: activeTracker.partnerEmail || '',
          authorId: user.uid,
          readerSlot: noteSlot,
          issueId: noteModalIssue.id,
          issueLabel: noteModalIssue.label,
          rating: noteRating,
          comment: trimmed,
          createdAt: serverTimestamp(),
          updatedAt: serverTimestamp()
        });
      }
      flashNotice('Note saved');
      setNoteModalIssue(null);
    } catch (err) {
      setAppError('Could not save note.');
      try {
        handleFirestoreError(err, OperationType.WRITE, `issueNotes/${noteId}`);
      } catch {
        // logged
      }
    } finally {
      setNoteSaving(false);
    }
  }

  async function handleDeleteNote(noteId) {
    setNoteSaving(true);
    try {
      await deleteDoc(doc(db, 'issueNotes', noteId));
      setNoteRating(0);
      setNoteComment('');
      flashNotice('Note deleted');
    } catch (err) {
      setAppError('Could not delete note.');
      try {
        handleFirestoreError(err, OperationType.DELETE, `issueNotes/${noteId}`);
      } catch {
        // logged
      }
    } finally {
      setNoteSaving(false);
    }
  }

  // Filtering & progress calculations
  const scopedIssues = useMemo(() => {
    return ALL_ISSUES.filter((issue) => {
      if (!includePrelude && issue.isPrelude) return false;
      if (essentialsOnly && !isEssential(issue)) return false;
      return true;
    });
  }, [includePrelude, essentialsOnly, essentialOverrides]);

  const scopedIndexMap = useMemo(() => {
    const map = new Map();
    scopedIssues.forEach((issue, idx) => map.set(issue.id, idx + 1));
    return map;
  }, [scopedIssues]);

  const stats = useMemo(() => {
    let r1 = 0;
    let r2 = 0;
    let both = 0;
    for (const issue of scopedIssues) {
      const d1 = r1DoneSet.has(issue.id);
      const d2 = r2DoneSet.has(issue.id);
      if (d1) r1++;
      if (d2) r2++;
      if (d1 && d2) both++;
    }
    const total = scopedIssues.length;
    return {
      total,
      r1,
      r2,
      both,
      r1Pct: total ? Math.round((r1 / total) * 100) : 0,
      r2Pct: total ? Math.round((r2 / total) * 100) : 0,
      bothPct: total ? Math.round((both / total) * 100) : 0
    };
  }, [scopedIssues, r1DoneSet, r2DoneSet]);

  const availableBanners = useMemo(
    () => (includePrelude ? BANNERS : BANNERS.filter((b) => b !== 'Prelude')),
    [includePrelude]
  );

  const effectiveBanner = availableBanners.includes(bannerFilter) ? bannerFilter : 'All';

  function matchesFilters(issue) {
    if (!includePrelude && issue.isPrelude) return false;
    if (essentialsOnly && !isEssential(issue)) return false;
    if (effectiveBanner !== 'All' && issue.banner !== effectiveBanner) return false;

    if (hideDone) {
      const d1 = r1DoneSet.has(issue.id);
      const d2 = r2DoneSet.has(issue.id);
      if (readerView === 'reader1' && d1) return false;
      if (readerView === 'reader2' && d2) return false;
      if (readerView === 'both' && d1 && d2) return false;
    }

    if (searchQuery.trim()) {
      const q = searchQuery.trim().toLowerCase();
      const phase = PHASES.find((p) => p.id === issue.phaseId);
      const hay = `${issue.label} ${issue.banner} ${issue.note} ${phase?.title || ''}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  }

  const visiblePhases = useMemo(() => {
    return PHASES.filter((p) => includePrelude || !p.isPrelude)
      .map((phase) => {
        const phaseScoped = phase.issueIds
          .map((id) => ISSUE_BY_ID.get(id))
          .filter((i) => !essentialsOnly || isEssential(i));
        const phaseVisible = phaseScoped.filter(matchesFilters);
        const r1Count = phaseScoped.filter((i) => r1DoneSet.has(i.id)).length;
        const r2Count = phaseScoped.filter((i) => r2DoneSet.has(i.id)).length;
        return {
          phase,
          phaseScoped,
          phaseVisible,
          r1Count,
          r2Count
        };
      })
      .filter((p) => p.phaseVisible.length > 0);
  }, [
    includePrelude,
    essentialsOnly,
    essentialOverrides,
    effectiveBanner,
    hideDone,
    readerView,
    searchQuery,
    r1DoneSet,
    r2DoneSet
  ]);

  const totalVisibleIssues = useMemo(
    () => visiblePhases.reduce((acc, p) => acc + p.phaseVisible.length, 0),
    [visiblePhases]
  );

  function getNextUnreadIssue(targetSlot) {
    const slot = targetSlot || (readerView === 'reader2' ? 'reader2' : isPartner ? 'reader2' : 'reader1');
    const doneSet = slot === 'reader1' ? r1DoneSet : r2DoneSet;
    return (
      ALL_ISSUES.find((i) => matchesFilters(i) && !doneSet.has(i.id)) ||
      scopedIssues.find((i) => !doneSet.has(i.id)) ||
      null
    );
  }

  async function handleCopyIssue(issue) {
    const text = getSearchCopyText(issue);
    const ok = await copyTextToClipboard(text);
    if (!ok) {
      setAppError(`Could not access clipboard. Copy manually: ${text}`);
      return;
    }
    setCopiedIssueId(issue.id);
    setCopyToast(text);
    if (copyTimerRef.current) clearTimeout(copyTimerRef.current);
    copyTimerRef.current = setTimeout(() => {
      setCopiedIssueId(null);
      setCopyToast('');
    }, 2200);
  }

  async function handleCopyNextUnread(targetSlot) {
    const next = getNextUnreadIssue(targetSlot);
    if (!next) return;
    await handleCopyIssue(next);
  }

  function jumpToNextUnread(targetSlot) {
    const slot = targetSlot || (readerView === 'reader2' ? 'reader2' : isPartner ? 'reader2' : 'reader1');
    const doneSet = slot === 'reader1' ? r1DoneSet : r2DoneSet;
    let next = ALL_ISSUES.find((i) => matchesFilters(i) && !doneSet.has(i.id));
    if (!next) {
      next = scopedIssues.find((i) => !doneSet.has(i.id));
      if (!next) return;
      setSearchQuery('');
      setBannerFilter('All');
    }
    setCollapsedPhases((prev) => {
      if (!prev.has(next.phaseId)) return prev;
      const copy = new Set(prev);
      copy.delete(next.phaseId);
      return copy;
    });
    requestAnimationFrame(() => {
      const row = document.querySelector(`[data-issue-id="${next.id}"]`);
      if (row) {
        row.scrollIntoView({ behavior: 'smooth', block: 'center' });
        row.classList.remove('highlight-pulse');
        void row.offsetWidth;
        row.classList.add('highlight-pulse');
      }
    });
  }

  const r1Theme = READER_COLORS[activeTracker.reader1Color] || READER_COLORS.blue;
  const r2Theme = READER_COLORS[activeTracker.reader2Color] || READER_COLORS.emerald;
  const hasCustomEssentials = Object.keys(essentialOverrides).length > 0;

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <div className="max-w-5xl mx-auto px-3 sm:px-6 py-4 sm:py-6 space-y-4">
        {/* Top Navigation & Brand Header */}
        <header className="bg-slate-900/90 border border-slate-800 rounded-2xl p-4 sm:p-5 space-y-4 shadow-lg">
          <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3">
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <div className="inline-flex items-center justify-center w-8 h-8 rounded-lg bg-rose-500/20 border border-rose-500/40 text-rose-400 shrink-0">
                  <BookOpen className="w-4 h-4" />
                </div>
                <h1 className="text-lg sm:text-xl font-bold tracking-tight text-white truncate">
                  {activeTracker.title}
                </h1>
                {savingNotice && (
                  <span className="text-xs font-medium px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                    {savingNotice}
                  </span>
                )}
              </div>
              <p className="text-xs text-slate-400 mt-1.5">
                Full chronological 2015 Secret Wars reading checklist for{' '}
                <span className={`font-semibold ${r1Theme.text}`}>{activeTracker.reader1Name}</span> &amp;{' '}
                <span className={`font-semibold ${r2Theme.text}`}>{activeTracker.reader2Name}</span>.
                {activeTracker.partnerEmail ? (
                  <span className="ml-1.5 text-slate-300">
                    • Shared live with <span className="font-medium text-white">{activeTracker.partnerEmail}</span>
                  </span>
                ) : user ? (
                  <span className="ml-1.5 text-slate-400">
                    • Tracking both readers here (add Reader 2’s email in Family Setup to sync across two devices)
                  </span>
                ) : (
                  <span className="ml-1.5 text-slate-400">
                    • Sign in with Google on your first checkmark to save &amp; sync your progress
                  </span>
                )}
              </p>
            </div>

            {/* Auth & Setup Controls */}
            <div className="flex flex-wrap items-center gap-2 shrink-0">
              {allTrackers.length > 1 && (
                <select
                  aria-label="Switch tracker"
                  value={activeTracker.id || ''}
                  onChange={(e) => setSelectedTrackerId(e.target.value)}
                  className="text-xs rounded-lg bg-slate-950 border border-slate-700 text-slate-200 px-2.5 py-1.5 focus:outline-none focus:ring-1 focus:ring-rose-500"
                >
                  {allTrackers.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.title} {t.ownerId === user?.uid ? '(Yours)' : '(Shared)'}
                    </option>
                  ))}
                </select>
              )}

              <button
                type="button"
                onClick={openSettingsModal}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-slate-800 hover:bg-slate-700 text-slate-100 border border-slate-700 transition cursor-pointer"
              >
                <Users className="w-3.5 h-3.5 text-amber-400" />
                <span>{isPartner ? 'My Profile' : 'Family Setup'}</span>
              </button>

              {authReady && !user ? (
                <button
                  type="button"
                  onClick={handleSignIn}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-rose-500 hover:bg-rose-400 text-white transition cursor-pointer"
                >
                  <LogIn className="w-3.5 h-3.5" />
                  Sign in with Google
                </button>
              ) : user ? (
                <div className="inline-flex items-center gap-2 pl-2 pr-1.5 py-1 rounded-lg bg-slate-950 border border-slate-800">
                  {user.photoURL ? (
                    <img
                      src={user.photoURL}
                      alt=""
                      className="w-5 h-5 rounded-full object-cover"
                      referrerPolicy="no-referrer"
                    />
                  ) : null}
                  <span className="text-xs text-slate-300 max-w-[120px] truncate hidden sm:inline">
                    {user.displayName || user.email}
                  </span>
                  <button
                    type="button"
                    onClick={signOutUser}
                    title="Sign out"
                    className="p-1 rounded text-slate-400 hover:text-white hover:bg-slate-800 transition cursor-pointer"
                  >
                    <LogOut className="w-3.5 h-3.5" />
                  </button>
                </div>
              ) : null}
            </div>
          </div>

          {/* Auth / App Error Alerts */}
          {(authError || showOpenBrowserLink) && (
            <div
              role="alert"
              className="rounded-xl bg-amber-500/10 border border-amber-500/35 px-3.5 py-2.5 text-xs text-amber-200 flex flex-wrap items-center justify-between gap-2"
            >
              <span>{authError || 'If Google Sign-In is blocked inside this preview frame, open the app directly in your browser:'}</span>
              <a
                href={getStandaloneUrl()}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 font-semibold text-amber-300 underline hover:text-white"
              >
                Open in Browser to Sign In
                <ExternalLink className="w-3.5 h-3.5" />
              </a>
            </div>
          )}

          {appError && (
            <div
              role="alert"
              className="rounded-xl bg-rose-500/10 border border-rose-500/35 px-3.5 py-2.5 text-xs text-rose-200 flex items-center justify-between gap-2"
            >
              <span>{appError}</span>
              <button
                type="button"
                onClick={() => setAppError('')}
                className="text-rose-300 hover:text-white cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          )}

          {/* Dual Progress Cards (Reader 1, Reader 2, Both / Spoiler-Safe) */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
            {/* Reader 1 Card */}
            <div className={`rounded-xl p-3 border ${r1Theme.bgSoft} ${r1Theme.border} space-y-2`}>
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-1.5 min-w-0">
                  <span className={`w-2.5 h-2.5 rounded-full ${r1Theme.bg} shrink-0`} />
                  <span className="text-xs font-bold text-white truncate">{activeTracker.reader1Name}</span>
                  {isOwner && (
                    <span className="text-[11px] text-slate-400">(You)</span>
                  )}
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <button
                    type="button"
                    onClick={() => handleCopyNextUnread('reader1')}
                    className="text-xs text-slate-300 hover:text-white inline-flex items-center gap-0.5 cursor-pointer"
                    title={`Copy ${activeTracker.reader1Name}’s next unread comic for Marvel app`}
                  >
                    <Copy className="w-3 h-3" />
                  </button>
                  <button
                    type="button"
                    onClick={() => jumpToNextUnread('reader1')}
                    className="text-xs text-slate-300 hover:text-white inline-flex items-center gap-0.5 cursor-pointer"
                    title={`Jump to ${activeTracker.reader1Name}’s next unread comic`}
                  >
                    Next <ArrowDown className="w-3 h-3" />
                  </button>
                </div>
              </div>
              <div className="flex items-baseline justify-between text-xs tabular-nums">
                <span className="font-semibold text-white">
                  {stats.r1} / {stats.total}
                </span>
                <span className={`font-bold ${r1Theme.text}`}>{stats.r1Pct}%</span>
              </div>
              <div className="w-full h-2 rounded-full bg-slate-950/70 overflow-hidden">
                <div className={`h-full ${r1Theme.bar} transition-all duration-300`} style={{ width: `${stats.r1Pct}%` }} />
              </div>
            </div>

            {/* Reader 2 Card */}
            <div className={`rounded-xl p-3 border ${r2Theme.bgSoft} ${r2Theme.border} space-y-2`}>
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-1.5 min-w-0">
                  <span className={`w-2.5 h-2.5 rounded-full ${r2Theme.bg} shrink-0`} />
                  <span className="text-xs font-bold text-white truncate">{activeTracker.reader2Name}</span>
                  {isPartner && (
                    <span className="text-[11px] text-slate-400">(You)</span>
                  )}
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <button
                    type="button"
                    onClick={() => handleCopyNextUnread('reader2')}
                    className="text-xs text-slate-300 hover:text-white inline-flex items-center gap-0.5 cursor-pointer"
                    title={`Copy ${activeTracker.reader2Name}’s next unread comic for Marvel app`}
                  >
                    <Copy className="w-3 h-3" />
                  </button>
                  <button
                    type="button"
                    onClick={() => jumpToNextUnread('reader2')}
                    className="text-xs text-slate-300 hover:text-white inline-flex items-center gap-0.5 cursor-pointer"
                    title={`Jump to ${activeTracker.reader2Name}’s next unread comic`}
                  >
                    Next <ArrowDown className="w-3 h-3" />
                  </button>
                </div>
              </div>
              <div className="flex items-baseline justify-between text-xs tabular-nums">
                <span className="font-semibold text-white">
                  {stats.r2} / {stats.total}
                </span>
                <span className={`font-bold ${r2Theme.text}`}>{stats.r2Pct}%</span>
              </div>
              <div className="w-full h-2 rounded-full bg-slate-950/70 overflow-hidden">
                <div className={`h-full ${r2Theme.bar} transition-all duration-300`} style={{ width: `${stats.r2Pct}%` }} />
              </div>
            </div>

            {/* Shared / Spoiler-Safe Card */}
            <div className="rounded-xl p-3 border border-slate-800 bg-slate-950/70 space-y-2">
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-bold text-slate-200 inline-flex items-center gap-1.5">
                  <CheckCheck className="w-3.5 h-3.5 text-emerald-400" />
                  Both Finished
                </span>
                <span className="text-xs text-slate-400">Spoiler-safe</span>
              </div>
              <div className="flex items-baseline justify-between text-xs tabular-nums">
                <span className="font-semibold text-white">
                  {stats.both} / {stats.total}
                </span>
                <span className="font-bold text-emerald-400">{stats.bothPct}%</span>
              </div>
              <div className="w-full h-2 rounded-full bg-slate-800 overflow-hidden">
                <div className="h-full bg-emerald-400 transition-all duration-300" style={{ width: `${stats.bothPct}%` }} />
              </div>
            </div>
          </div>

          {/* Primary Toggles & Reader View Selector */}
          <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-slate-800">
            <div className="flex flex-wrap items-center gap-x-5 gap-y-2.5">
              <ToggleSwitch
                checked={essentialsOnly}
                onChange={() => setEssentialsOnly((v) => !v)}
                label="Essentials Only"
                icon={<Star className="w-3.5 h-3.5 text-amber-400 fill-amber-400" />}
              />
              <ToggleSwitch
                checked={includePrelude}
                onChange={() => setIncludePrelude((v) => !v)}
                label="Include Prelude (Avengers / Illuminati)"
              />
              <ToggleSwitch
                checked={hideDone}
                onChange={() => setHideDone((v) => !v)}
                label="Hide Completed"
              />
            </div>

            {/* Reader View Switcher */}
            <div className="flex items-center gap-1 bg-slate-950 p-1 rounded-lg border border-slate-800 text-xs">
              <button
                type="button"
                onClick={() => setReaderView('both')}
                className={`px-2.5 py-1 rounded-md font-medium transition cursor-pointer ${
                  readerView === 'both' ? 'bg-slate-800 text-white' : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                Side-by-Side
              </button>
              <button
                type="button"
                onClick={() => setReaderView('reader1')}
                className={`px-2.5 py-1 rounded-md font-medium transition cursor-pointer truncate max-w-[90px] ${
                  readerView === 'reader1' ? `${r1Theme.bg} text-white` : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                {activeTracker.reader1Name}
              </button>
              <button
                type="button"
                onClick={() => setReaderView('reader2')}
                className={`px-2.5 py-1 rounded-md font-medium transition cursor-pointer truncate max-w-[90px] ${
                  readerView === 'reader2' ? `${r2Theme.bg} text-white` : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                {activeTracker.reader2Name}
              </button>
            </div>
          </div>

          {/* Mobile Filters Toggle */}
          <div className="sm:hidden flex items-center justify-between pt-1">
            <span className="text-xs text-slate-400 tabular-nums">
              Showing {totalVisibleIssues} of {stats.total} issues
            </span>
            <button
              type="button"
              onClick={() => setMobileFiltersOpen((v) => !v)}
              className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-medium bg-slate-800 text-slate-200 border border-slate-700 cursor-pointer"
            >
              <Filter className="w-3.5 h-3.5" />
              Search &amp; Banners
            </button>
          </div>

          {/* Search & Banner Filters */}
          <div className={`${mobileFiltersOpen ? 'flex' : 'hidden'} sm:flex flex-col gap-3 pt-2 border-t border-slate-800`}>
            <div className="flex flex-col sm:flex-row gap-2 sm:items-center sm:justify-between">
              <div className="relative flex-1 max-w-md">
                <Search className="w-4 h-4 text-slate-400 absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  type="search"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Search title, issue, or phase (e.g. Thors, Logan, #5)..."
                  className="w-full pl-8 pr-3 py-1.5 text-xs rounded-lg bg-slate-950 border border-slate-700 text-slate-100 placeholder:text-slate-500 focus:outline-none focus:ring-1 focus:ring-rose-500"
                />
              </div>

              <div className="flex items-center gap-3 text-xs">
                <span className="hidden sm:inline text-slate-400 tabular-nums">
                  Showing {totalVisibleIssues} of {stats.total} issues
                </span>
                <button
                  type="button"
                  onClick={() => setCollapsedPhases(new Set())}
                  className="px-2 py-1 rounded text-slate-400 hover:text-white hover:bg-slate-800 transition cursor-pointer"
                >
                  Expand All
                </button>
                <button
                  type="button"
                  onClick={() => setCollapsedPhases(new Set(PHASES.map((p) => p.id)))}
                  className="px-2 py-1 rounded text-slate-400 hover:text-white hover:bg-slate-800 transition cursor-pointer"
                >
                  Collapse All
                </button>
              </div>
            </div>

            <div className="flex items-center gap-1.5 overflow-x-auto pb-1 whitespace-nowrap">
              {availableBanners.map((b) => {
                const count = scopedIssues.filter((i) => b === 'All' || i.banner === b).length;
                const active = effectiveBanner === b;
                return (
                  <button
                    key={b}
                    type="button"
                    onClick={() => setBannerFilter(b)}
                    className={`px-2.5 py-1 rounded-full text-xs font-medium transition cursor-pointer border ${
                      active
                        ? 'bg-rose-500 text-white border-rose-400'
                        : 'bg-slate-950 text-slate-400 border-slate-800 hover:text-slate-200 hover:border-slate-600'
                    }`}
                  >
                    {b} <span className="opacity-75 tabular-nums">({count})</span>
                  </button>
                );
              })}
            </div>
          </div>
        </header>

        {/* Helper Tip Row */}
        <div className="flex flex-wrap items-center justify-between gap-2 px-1 text-xs text-slate-400">
          <span className="inline-flex items-center gap-1.5">
            <Sparkles className="w-3.5 h-3.5 text-amber-400 shrink-0" />
            Tap the copy icon on any comic to copy its title &amp; issue for the Marvel app, click <span className="text-amber-400">★</span> for Essentials, or use the note icon to rate &amp; discuss.
          </span>
          {hasCustomEssentials && (
            <button
              type="button"
              onClick={handleResetEssentials}
              className="inline-flex items-center gap-1 text-rose-400 hover:text-rose-300 hover:underline cursor-pointer"
            >
              <RotateCcw className="w-3 h-3" />
              Reset custom essentials
            </button>
          )}
        </div>

        {/* Chronological Phase Accordions */}
        <main className="space-y-3">
          {visiblePhases.map(({ phase, phaseScoped, phaseVisible, r1Count, r2Count }) => {
            const collapsed = collapsedPhases.has(phase.id);
            const r1AllDone = r1Count === phaseScoped.length;
            const r2AllDone = r2Count === phaseScoped.length;

            return (
              <section
                key={phase.id}
                className="bg-slate-900/80 border border-slate-800 rounded-2xl overflow-hidden shadow-sm"
              >
                {/* Phase Header */}
                <div className="px-3.5 sm:px-4 py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2.5 bg-slate-900">
                  <button
                    type="button"
                    onClick={() =>
                      setCollapsedPhases((prev) => {
                        const next = new Set(prev);
                        if (next.has(phase.id)) next.delete(phase.id);
                        else next.add(phase.id);
                        return next;
                      })
                    }
                    className="flex items-start gap-2.5 text-left flex-1 min-w-0 cursor-pointer"
                  >
                    {collapsed ? (
                      <ChevronRight className="w-4 h-4 text-slate-400 mt-0.5 shrink-0" />
                    ) : (
                      <ChevronDown className="w-4 h-4 text-slate-400 mt-0.5 shrink-0" />
                    )}
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <h2 className="text-sm font-bold text-white">{phase.title}</h2>
                        <span className="text-xs font-mono tabular-nums px-1.5 py-0.5 rounded bg-slate-800 text-slate-300">
                          {phaseScoped.length} issues
                        </span>
                      </div>
                      <p className="text-xs text-slate-400 mt-0.5">{phase.subtitle}</p>
                    </div>
                  </button>

                  {/* Phase per-reader counters & bulk toggles */}
                  <div className="flex flex-wrap items-center gap-2 shrink-0 pl-6 sm:pl-0">
                    {(readerView === 'both' || readerView === 'reader1') && (
                      <button
                        type="button"
                        disabled={Boolean(activeTracker.id && !isOwner)}
                        onClick={() => handleBulkPhase(phase, 'reader1', !r1AllDone)}
                        title={
                          activeTracker.id && !isOwner
                            ? `${activeTracker.reader1Name}’s progress`
                            : `${r1AllDone ? 'Unmark' : 'Mark'} all in this phase for ${activeTracker.reader1Name}`
                        }
                        className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-medium border transition ${
                          activeTracker.id && !isOwner
                            ? 'opacity-70 cursor-default'
                            : 'cursor-pointer hover:brightness-110'
                        } ${r1Theme.bgSoft} ${r1Theme.border} text-slate-100`}
                      >
                        <span className={`w-2 h-2 rounded-full ${r1Theme.bg}`} />
                        <span className="max-w-[72px] truncate">{activeTracker.reader1Name}</span>
                        <span className="font-mono tabular-nums opacity-90">
                          {r1Count}/{phaseScoped.length}
                        </span>
                      </button>
                    )}

                    {(readerView === 'both' || readerView === 'reader2') && (
                      <button
                        type="button"
                        onClick={() => handleBulkPhase(phase, 'reader2', !r2AllDone)}
                        title={`${r2AllDone ? 'Unmark' : 'Mark'} all in this phase for ${activeTracker.reader2Name}`}
                        className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-medium border transition cursor-pointer hover:brightness-110 ${r2Theme.bgSoft} ${r2Theme.border} text-slate-100`}
                      >
                        <span className={`w-2 h-2 rounded-full ${r2Theme.bg}`} />
                        <span className="max-w-[72px] truncate">{activeTracker.reader2Name}</span>
                        <span className="font-mono tabular-nums opacity-90">
                          {r2Count}/{phaseScoped.length}
                        </span>
                      </button>
                    )}
                  </div>
                </div>

                {/* Column Header Sub-bar when expanded */}
                {!collapsed && (
                  <div className="hidden sm:flex items-center gap-3 px-4 py-1.5 bg-slate-950/60 border-t border-slate-800/80 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                    <span className="w-8 text-right">#</span>
                    <span className="flex-1">Comic Issue</span>
                    <span className="w-24 text-center">Copy / Notes / ★</span>
                    {(readerView === 'both' || readerView === 'reader1') && (
                      <span className={`w-20 text-center truncate ${r1Theme.text}`}>
                        {activeTracker.reader1Name}
                      </span>
                    )}
                    {(readerView === 'both' || readerView === 'reader2') && (
                      <span className={`w-20 text-center truncate ${r2Theme.text}`}>
                        {activeTracker.reader2Name}
                      </span>
                    )}
                  </div>
                )}

                {/* Issue Rows */}
                {!collapsed && (
                  <div className="divide-y divide-slate-800/80 border-t border-slate-800">
                    {phaseVisible.map((issue) => {
                      const d1 = r1DoneSet.has(issue.id);
                      const d2 = r2DoneSet.has(issue.id);
                      const bothDone = d1 && d2;
                      const ess = isEssential(issue);
                      const seqNum = scopedIndexMap.get(issue.id) || issue.order;
                      const issueNotesList = notesByIssue.get(issue.id) || [];
                      const isCopied = copiedIssueId === issue.id;

                      const rowDimmed =
                        (readerView === 'both' && bothDone) ||
                        (readerView === 'reader1' && d1) ||
                        (readerView === 'reader2' && d2);

                      return (
                        <div
                          key={issue.id}
                          data-issue-id={issue.id}
                          className={`flex flex-wrap sm:flex-nowrap items-center gap-2.5 sm:gap-3 px-3.5 sm:px-4 py-2.5 hover:bg-slate-800/40 transition ${
                            rowDimmed ? 'opacity-65' : ''
                          }`}
                        >
                          {/* Chronological sequence number */}
                          <span className="text-xs font-mono tabular-nums text-slate-500 w-7 sm:w-8 text-right shrink-0">
                            {seqNum}.
                          </span>

                          {/* Title, Banner & Note */}
                          <div className="flex-1 min-w-[180px]">
                            <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                              <span
                                className={`text-xs sm:text-sm font-medium ${
                                  rowDimmed ? 'line-through text-slate-400' : 'text-slate-100'
                                }`}
                              >
                                {issue.label}
                              </span>
                              <span className={`text-[11px] px-1.5 py-0.5 rounded leading-none ${getBannerBadgeClass(issue.banner)}`}>
                                {issue.banner}
                              </span>
                              {bothDone && (
                                <span className="inline-flex items-center gap-1 text-[11px] px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 leading-none">
                                  <ShieldCheck className="w-3 h-3" />
                                  Both read
                                </span>
                              )}
                            </div>
                            {issue.note && (
                              <p className="text-xs text-slate-400 mt-0.5">{issue.note}</p>
                            )}
                            {issueNotesList.length > 0 && (
                              <div className="flex flex-wrap gap-1.5 mt-1">
                                {issueNotesList.map((n) => {
                                  const slotName =
                                    n.readerSlot === 'reader1'
                                      ? activeTracker.reader1Name
                                      : activeTracker.reader2Name;
                                  const slotTheme = n.readerSlot === 'reader1' ? r1Theme : r2Theme;
                                  return (
                                    <button
                                      key={n.id}
                                      type="button"
                                      onClick={() => openNoteModal(issue)}
                                      className={`inline-flex items-center gap-1 text-[11px] px-2 py-0.5 rounded-full border ${slotTheme.bgSoft} ${slotTheme.border} text-slate-200 max-w-full cursor-pointer hover:brightness-110`}
                                    >
                                      <span className="font-semibold">{slotName}:</span>
                                      {n.rating > 0 && (
                                        <span className="text-amber-400">{'★'.repeat(n.rating)}</span>
                                      )}
                                      {n.comment && (
                                        <span className="truncate max-w-[180px] text-slate-300">
                                          “{n.comment}”
                                        </span>
                                      )}
                                    </button>
                                  );
                                })}
                              </div>
                            )}
                          </div>

                          {/* Actions: Copy, Note & Essential Star */}
                          <div className="flex items-center gap-1 shrink-0 sm:w-24 sm:justify-center">
                            <button
                              type="button"
                              onClick={() => handleCopyIssue(issue)}
                              title={`Copy "${getSearchCopyText(issue)}" for Marvel app`}
                              aria-label={`Copy ${getSearchCopyText(issue)}`}
                              className={`p-1.5 rounded-lg transition cursor-pointer hover:bg-slate-800 ${
                                isCopied
                                  ? 'text-emerald-400 bg-emerald-500/15'
                                  : 'text-slate-400 hover:text-white'
                              }`}
                            >
                              {isCopied ? (
                                <Check className="w-3.5 h-3.5 stroke-[2.5]" />
                              ) : (
                                <Copy className="w-3.5 h-3.5" />
                              )}
                            </button>

                            <button
                              type="button"
                              onClick={() => openNoteModal(issue)}
                              title="Add or view reading notes & star rating"
                              aria-label={`Notes for ${issue.label}`}
                              className={`p-1.5 rounded-lg transition cursor-pointer hover:bg-slate-800 ${
                                issueNotesList.length > 0
                                  ? 'text-sky-400'
                                  : 'text-slate-600 hover:text-slate-300'
                              }`}
                            >
                              <MessageSquare className="w-3.5 h-3.5" />
                            </button>

                            <button
                              type="button"
                              onClick={() => handleToggleEssential(issue)}
                              title={
                                ess
                                  ? 'Essential (click to remove from Essentials)'
                                  : 'Optional (click to add to Essentials)'
                              }
                              aria-label={`Toggle essential for ${issue.label}`}
                              className={`p-1.5 rounded-lg transition cursor-pointer hover:bg-slate-800 ${
                                ess
                                  ? 'text-amber-400'
                                  : 'text-slate-600 hover:text-slate-300'
                              }`}
                            >
                              <Star className={`w-4 h-4 ${ess ? 'fill-amber-400' : ''}`} />
                            </button>
                          </div>

                          {/* Two-Reader Checkboxes */}
                          <div className="flex items-center gap-2 ml-auto sm:ml-0 shrink-0">
                            {(readerView === 'both' || readerView === 'reader1') && (
                              <div className="sm:w-20 flex justify-center">
                                <button
                                  type="button"
                                  disabled={Boolean(activeTracker.id && !isOwner)}
                                  onClick={() => handleToggleDone(issue.id, 'reader1')}
                                  aria-label={`Mark ${issue.label} ${d1 ? 'unread' : 'done'} for ${activeTracker.reader1Name}`}
                                  className={`inline-flex items-center justify-center gap-1.5 px-2.5 sm:px-0 sm:w-8 h-8 rounded-lg border text-xs font-medium transition ${
                                    activeTracker.id && !isOwner
                                      ? 'cursor-not-allowed opacity-75'
                                      : 'cursor-pointer'
                                  } ${
                                    d1
                                      ? `${r1Theme.bg} border-transparent text-white shadow-sm`
                                      : 'bg-slate-950 border-slate-700 text-slate-400 hover:border-slate-500'
                                  }`}
                                >
                                  {d1 ? (
                                    <Check className="w-4 h-4 stroke-[2.5]" />
                                  ) : (
                                    <span className="w-3.5 h-3.5 rounded-sm border border-slate-600 sm:border-0" />
                                  )}
                                  <span className="sm:hidden max-w-[60px] truncate">
                                    {activeTracker.reader1Name}
                                  </span>
                                </button>
                              </div>
                            )}

                            {(readerView === 'both' || readerView === 'reader2') && (
                              <div className="sm:w-20 flex justify-center">
                                <button
                                  type="button"
                                  onClick={() => handleToggleDone(issue.id, 'reader2')}
                                  aria-label={`Mark ${issue.label} ${d2 ? 'unread' : 'done'} for ${activeTracker.reader2Name}`}
                                  className={`inline-flex items-center justify-center gap-1.5 px-2.5 sm:px-0 sm:w-8 h-8 rounded-lg border text-xs font-medium transition cursor-pointer ${
                                    d2
                                      ? `${r2Theme.bg} border-transparent text-white shadow-sm`
                                      : 'bg-slate-950 border-slate-700 text-slate-400 hover:border-slate-500'
                                  }`}
                                >
                                  {d2 ? (
                                    <Check className="w-4 h-4 stroke-[2.5]" />
                                  ) : (
                                    <span className="w-3.5 h-3.5 rounded-sm border border-slate-600 sm:border-0" />
                                  )}
                                  <span className="sm:hidden max-w-[60px] truncate">
                                    {activeTracker.reader2Name}
                                  </span>
                                </button>
                              </div>
                            )}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </section>
            );
          })}

          {visiblePhases.length === 0 && (
            <div className="bg-slate-900 border border-slate-800 rounded-2xl p-8 text-center space-y-2">
              <p className="text-sm font-semibold text-white">No comics match your current filters</p>
              <p className="text-xs text-slate-400">
                Try clearing your search, turning off “Hide Completed”, or selecting “All” banners.
              </p>
              <button
                type="button"
                onClick={() => {
                  setSearchQuery('');
                  setBannerFilter('All');
                  setHideDone(false);
                }}
                className="mt-2 px-3 py-1.5 rounded-lg text-xs font-medium bg-rose-500 hover:bg-rose-400 text-white cursor-pointer"
              >
                Reset Filters
              </button>
            </div>
          )}
        </main>
      </div>

      {/* Family Setup & Sharing Modal */}
      {settingsOpen && (
        <div
          className="fixed inset-0 z-50 bg-black/70 backdrop-blur-xs flex items-center justify-center p-4"
          onClick={(e) => {
            if (e.target === e.currentTarget) setSettingsOpen(false);
          }}
        >
          <div className="bg-slate-900 border border-slate-700 rounded-2xl max-w-md w-full p-5 space-y-4 shadow-2xl">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-bold text-white inline-flex items-center gap-2">
                <Settings2 className="w-4 h-4 text-rose-400" />
                {isPartner ? 'Reader Profile' : 'Family Reading Setup'}
              </h2>
              <button
                type="button"
                onClick={() => setSettingsOpen(false)}
                className="text-slate-400 hover:text-white cursor-pointer"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <form onSubmit={handleSaveSettings} className="space-y-4 text-xs">
              {isOwner && (
                <div>
                  <label className="block font-medium text-slate-300 mb-1">Tracker Title</label>
                  <input
                    type="text"
                    maxLength={80}
                    required
                    value={formTitle}
                    onChange={(e) => setFormTitle(e.target.value)}
                    className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-white focus:outline-none focus:ring-1 focus:ring-rose-500"
                  />
                </div>
              )}

              {isOwner && (
                <div className="p-3 rounded-xl bg-slate-950/70 border border-slate-800 space-y-2.5">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-white">Reader 1 (Owner)</span>
                    <span className="text-slate-400 truncate max-w-[180px]">{activeTracker.ownerEmail}</span>
                  </div>
                  <input
                    type="text"
                    maxLength={30}
                    required
                    placeholder="e.g. Dad"
                    value={formR1Name}
                    onChange={(e) => setFormR1Name(e.target.value)}
                    className="w-full px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-700 text-white focus:outline-none focus:ring-1 focus:ring-rose-500"
                  />
                  <div className="flex items-center gap-2">
                    <span className="text-slate-400">Badge color:</span>
                    {COLOR_KEYS.map((ck) => (
                      <button
                        key={ck}
                        type="button"
                        onClick={() => setFormR1Color(ck)}
                        className={`w-5 h-5 rounded-full ${READER_COLORS[ck].bg} cursor-pointer ${
                          formR1Color === ck ? 'ring-2 ring-white ring-offset-2 ring-offset-slate-950' : 'opacity-65 hover:opacity-100'
                        }`}
                        title={READER_COLORS[ck].label}
                      />
                    ))}
                  </div>
                </div>
              )}

              <div className="p-3 rounded-xl bg-slate-950/70 border border-slate-800 space-y-2.5">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-white">Reader 2</span>
                  <span className="text-slate-400">Your reading partner</span>
                </div>
                <input
                  type="text"
                  maxLength={30}
                  required
                  placeholder="e.g. Son’s name"
                  value={formR2Name}
                  onChange={(e) => setFormR2Name(e.target.value)}
                  className="w-full px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-700 text-white focus:outline-none focus:ring-1 focus:ring-rose-500"
                />
                <div className="flex items-center gap-2">
                  <span className="text-slate-400">Badge color:</span>
                  {COLOR_KEYS.map((ck) => (
                    <button
                      key={ck}
                      type="button"
                      onClick={() => setFormR2Color(ck)}
                      className={`w-5 h-5 rounded-full ${READER_COLORS[ck].bg} cursor-pointer ${
                        formR2Color === ck ? 'ring-2 ring-white ring-offset-2 ring-offset-slate-950' : 'opacity-65 hover:opacity-100'
                      }`}
                      title={READER_COLORS[ck].label}
                    />
                  ))}
                </div>

                {isOwner && (
                  <div className="pt-1.5 border-t border-slate-800 space-y-1">
                    <label className="block font-medium text-slate-300">
                      Reader 2 Google Email <span className="text-slate-500 font-normal">(optional)</span>
                    </label>
                    <input
                      type="email"
                      maxLength={254}
                      placeholder="son@gmail.com"
                      value={formPartnerEmail}
                      onChange={(e) => setFormPartnerEmail(e.target.value)}
                      className="w-full px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-700 text-white placeholder:text-slate-500 focus:outline-none focus:ring-1 focus:ring-rose-500"
                    />
                    <p className="text-[11px] text-slate-400">
                      Add your son’s Google email so he can sign in on his own phone or computer and check off his comics live. Leave blank if you’ll both check comics off on the same device.
                    </p>
                  </div>
                )}
              </div>

              {settingsFeedback && (
                <p className="text-rose-400 font-medium">{settingsFeedback}</p>
              )}

              <div className="flex justify-end gap-2 pt-1">
                <button
                  type="button"
                  onClick={() => setSettingsOpen(false)}
                  className="px-3.5 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 font-medium cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={settingsSaving}
                  className="px-4 py-2 rounded-lg bg-rose-500 hover:bg-rose-400 disabled:opacity-50 text-white font-semibold cursor-pointer"
                >
                  {settingsSaving ? 'Saving...' : 'Save Changes'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Per-Issue Notes & Rating Modal */}
      {noteModalIssue && (
        <div
          className="fixed inset-0 z-50 bg-black/70 backdrop-blur-xs flex items-center justify-center p-4"
          onClick={(e) => {
            if (e.target === e.currentTarget) setNoteModalIssue(null);
          }}
        >
          <div className="bg-slate-900 border border-slate-700 rounded-2xl max-w-md w-full p-5 space-y-4 shadow-2xl">
            <div className="flex items-start justify-between gap-2">
              <div>
                <h2 className="text-sm font-bold text-white">{noteModalIssue.label}</h2>
                <p className="text-xs text-slate-400 mt-0.5">Rate this issue or leave a favorite moment to discuss together.</p>
              </div>
              <button
                type="button"
                onClick={() => setNoteModalIssue(null)}
                className="text-slate-400 hover:text-white cursor-pointer"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Reader slot selector (owner can write for either; partner writes for reader2) */}
            {isOwner && (
              <div className="flex items-center gap-2 text-xs">
                <span className="text-slate-400">Note for:</span>
                <button
                  type="button"
                  onClick={() => switchNoteSlot('reader1')}
                  className={`px-2.5 py-1 rounded-lg border font-medium cursor-pointer ${
                    noteSlot === 'reader1'
                      ? `${r1Theme.bg} border-transparent text-white`
                      : 'bg-slate-950 border-slate-700 text-slate-300'
                  }`}
                >
                  {activeTracker.reader1Name}
                </button>
                <button
                  type="button"
                  onClick={() => switchNoteSlot('reader2')}
                  className={`px-2.5 py-1 rounded-lg border font-medium cursor-pointer ${
                    noteSlot === 'reader2'
                      ? `${r2Theme.bg} border-transparent text-white`
                      : 'bg-slate-950 border-slate-700 text-slate-300'
                  }`}
                >
                  {activeTracker.reader2Name}
                </button>
              </div>
            )}

            <form onSubmit={handleSaveNote} className="space-y-3 text-xs">
              {(() => {
                const existing = (notesByIssue.get(noteModalIssue.id) || []).find(
                  (n) => n.readerSlot === noteSlot
                );
                const readOnlyOtherAuthor = Boolean(existing && user && existing.authorId !== user.uid);
                return (
                  <>
                    {readOnlyOtherAuthor && (
                      <p className="rounded-lg bg-slate-950 border border-slate-800 px-3 py-2 text-slate-300">
                        Written by your reading partner (read-only). Switch reader tab to add your own note.
                      </p>
                    )}

                    <div className="space-y-1">
                      <label className="block font-medium text-slate-300">Rating</label>
                      <div className="flex items-center gap-1.5">
                        {[1, 2, 3, 4, 5].map((starVal) => (
                          <button
                            key={starVal}
                            type="button"
                            disabled={readOnlyOtherAuthor}
                            onClick={() => setNoteRating((prev) => (prev === starVal ? 0 : starVal))}
                            className={`p-1 transition ${readOnlyOtherAuthor ? 'cursor-default opacity-80' : 'cursor-pointer hover:scale-110'}`}
                            aria-label={`Rate ${starVal} stars`}
                          >
                            <Star
                              className={`w-6 h-6 ${
                                starVal <= noteRating
                                  ? 'text-amber-400 fill-amber-400'
                                  : 'text-slate-600'
                              }`}
                            />
                          </button>
                        ))}
                        {noteRating > 0 && (
                          <span className="text-slate-400 ml-1">{noteRating}/5</span>
                        )}
                      </div>
                    </div>

                    <div className="space-y-1">
                      <label className="block font-medium text-slate-300">Reaction / Favorite Moment</label>
                      <textarea
                        rows={3}
                        maxLength={500}
                        disabled={readOnlyOtherAuthor}
                        placeholder="What did you think of this issue?"
                        value={noteComment}
                        onChange={(e) => setNoteComment(e.target.value)}
                        className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-white placeholder:text-slate-500 disabled:opacity-70 focus:outline-none focus:ring-1 focus:ring-rose-500"
                      />
                      <div className="text-right text-[11px] text-slate-500 tabular-nums">
                        {noteComment.length}/500
                      </div>
                    </div>

                    <div className="flex items-center justify-between pt-1">
                      {existing && (!readOnlyOtherAuthor || isOwner) ? (
                        <button
                          type="button"
                          disabled={noteSaving}
                          onClick={() => handleDeleteNote(existing.id)}
                          className="inline-flex items-center gap-1 text-rose-400 hover:text-rose-300 cursor-pointer"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                          Delete note
                        </button>
                      ) : (
                        <span />
                      )}

                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => setNoteModalIssue(null)}
                          className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 font-medium cursor-pointer"
                        >
                          {readOnlyOtherAuthor ? 'Close' : 'Cancel'}
                        </button>
                        {!readOnlyOtherAuthor && (
                          <button
                            type="submit"
                            disabled={noteSaving || (!noteComment.trim() && noteRating === 0)}
                            className="px-4 py-1.5 rounded-lg bg-rose-500 hover:bg-rose-400 disabled:opacity-50 text-white font-semibold cursor-pointer"
                          >
                            {noteSaving ? 'Saving...' : 'Save Note'}
                          </button>
                        )}
                      </div>
                    </div>
                  </>
                );
              })()}
            </form>
          </div>
        </div>
      )}

      {/* Copy Confirmation Toast */}
      {copyToast && (
        <div
          role="status"
          aria-live="polite"
          className="fixed bottom-4 left-1/2 -translate-x-1/2 z-50 max-w-[92vw] px-4 py-2.5 rounded-xl bg-slate-900 border border-emerald-500/50 text-xs text-slate-100 shadow-2xl flex items-center gap-2"
        >
          <Check className="w-4 h-4 text-emerald-400 shrink-0 stroke-[2.5]" />
          <span className="truncate">
            Copied <strong className="text-white">“{copyToast}”</strong> — ready to paste
          </span>
        </div>
      )}
    </div>
  );
}
