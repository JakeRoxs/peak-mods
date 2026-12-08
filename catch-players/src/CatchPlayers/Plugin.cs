using System;
using System.Reflection;
using BepInEx;
using BepInEx.Configuration;
using HarmonyLib;
using Photon.Pun;
using UnityEngine;

namespace CatchPlayers;

/// <summary>Adds falling-player catches to PEAK's existing reach action.</summary>
[BepInPlugin(PluginId, "Catch Players", "1.1.6")]
public sealed class Plugin : BaseUnityPlugin
{
    private const string PluginId = "tony4twentys.Catch_Players";
    private const string StopReachingRpc = "RPCA_StopReaching";
    private static ConfigEntry<float> pullStrength = null!;
    private static ConfigEntry<float> catchDistance = null!;
    private static ConfigEntry<float> catchAngle = null!;
    private static Action<Character, Vector3, float> dragTowards = null!;
    private static Action<Character> limitFalling = null!;
    private Harmony? harmony;

    private void Awake()
    {
        InitializeConfiguration(Config);

        try
        {
            InitializeBindings();

            var reach = RequireMethod(typeof(CharacterGrabbing), "Reach");
            harmony = new Harmony(PluginId);
            harmony.Patch(reach, postfix: new HarmonyMethod(typeof(Plugin), nameof(AfterReach)));
        }
        catch (Exception ex)
        {
            RemovePatches();
            Logger.LogError($"Catch Players could not load on this PEAK build: {ex}");
            return;
        }

        try
        {
            var update = RequireMethod(typeof(Character), "Update");
            RequireMethod(typeof(CharacterGrabbing), StopReachingRpc);
            harmony.Patch(update, postfix: new HarmonyMethod(typeof(Plugin), nameof(AfterCharacterUpdate)));
        }
        catch (Exception ex)
        {
            Logger.LogWarning($"Catch Players auto-release is unavailable on this PEAK build: {ex}");
        }

        Logger.LogInfo("Catch Players loaded.");
    }

    private void OnDestroy() => RemovePatches();

    private static void InitializeConfiguration(ConfigFile config)
    {
        pullStrength = config.Bind("General", "PullStrength", 100f,
            "How strong the pull should be when grabbing a player.");
        catchDistance = config.Bind("General", "CatchDistance", 4f,
            new ConfigDescription("Maximum distance in metres to catch a falling player.",
                new AcceptableValueRange<float>(0f, 100f)));
        catchAngle = config.Bind("General", "CatchAngle", 60f,
            new ConfigDescription("Maximum angle in degrees from where you are looking.",
                new AcceptableValueRange<float>(0f, 180f)));
    }

    private static void InitializeBindings()
    {
        // Resolve once, including non-public methods, rather than calling game internals
        // directly or reflecting on every reach.
        dragTowards = Bind<Action<Character, Vector3, float>>(
            RequireMethod(typeof(Character), "DragTowards", typeof(Vector3), typeof(float)));
        limitFalling = Bind<Action<Character>>(RequireMethod(typeof(Character), "LimitFalling"));
    }

    private void RemovePatches()
    {
        harmony?.UnpatchSelf();
        harmony = null;
    }

    private static MethodInfo RequireMethod(Type type, string name, params Type[] parameterTypes) =>
        AccessTools.DeclaredMethod(type, name, parameterTypes) ??
        throw new MissingMethodException(type.FullName, name);

    private static T Bind<T>(MethodInfo method) where T : Delegate =>
        (T)Delegate.CreateDelegate(typeof(T), method);

    private static void AfterReach(CharacterGrabbing __instance)
    {
        // Resolve the component without a direct reference to CharacterGrabbing.character,
        // which is not part of the public mod API.
        var helper = __instance.GetComponent<Character>();
        if (!CanReachCatch(helper))
            return;

        var strength = pullStrength.Value;
        if (strength <= 0f || float.IsNaN(strength) || float.IsInfinity(strength))
            return;

        ApplyReachCatch(helper, strength);
    }

    private static bool CanReachCatch(Character helper) =>
        helper && helper.data && !helper.data.isScoutmaster && !helper.data.dead && helper.data.isReaching;

    private static void ApplyReachCatch(Character helper, float strength)
    {
        var helperCenter = helper.Center;
        foreach (var target in Character.AllCharacters)
        {
            if (!CanCatchTarget(target, helper, helperCenter, out var distance))
                continue;

            if (!IsFalling(target.data))
                continue;

            // PEAK already pulls players caught in traps. Supplement its assist only
            // for falling players that vanilla Reach would not have pulled.
            if (target.refs is null || !target.refs.afflictions ||
                CharacterGrabbing.TargetCanBeHelped(target, helper))
                continue;

            CatchTarget(target, helper, helperCenter, distance, strength);
        }
    }

    private static bool CanCatchTarget(Character target, Character helper, Vector3 helperCenter, out float distance)
    {
        distance = 0f;
        if (!target || target == helper || !target.data || target.data.isScoutmaster || target.data.dead)
            return false;

        var offset = target.Center - helperCenter;
        distance = offset.magnitude;
        return distance <= catchDistance.Value &&
               Vector3.Angle(helper.data.lookDirection, offset) <= catchAngle.Value;
    }

    private static bool IsFalling(CharacterData data) =>
        !data.isGrounded && !data.isClimbing && !data.isRopeClimbing &&
        !data.isVineClimbing && data.avarageVelocity.y < 0f;

    private static void CatchTarget(Character target, Character helper, Vector3 helperCenter, float distance, float strength)
    {
        if (distance < helper.data.grabFriendDistance)
        {
            helper.data.grabFriendDistance = distance;
            helper.data.sinceGrabFriend = 0f;
        }

        // Reach runs for remote helpers too. Only the recipient's client applies physics.
        var view = target.refs?.view;
        if (!view || !view.IsMine)
            return;

        dragTowards(target, helperCenter, strength);
        limitFalling(target);
        if (GUIManager.instance)
            GUIManager.instance.Grasp();
    }

    private static void AfterCharacterUpdate(Character __instance)
    {
        var data = __instance.data;
        var view = __instance.refs?.view;
        if (!data || !view || !view.IsMine || data.isScoutmaster || !data.isReaching || !data.grabJoint)
            return;

        if (data.isGrounded || data.isClimbing || data.isRopeClimbing || data.isVineClimbing)
            view.RPC(StopReachingRpc, RpcTarget.All);
    }
}
