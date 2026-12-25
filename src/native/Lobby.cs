using System;
using System.IO;
using System.Linq;
using System.Text.Json;
using Heroes.StormReplayParser;

public class Lobby
{
    public static void Main()
    {
        try { Read(); }
        catch(Exception e){ Console.Error.WriteLine(e.Message); Environment.ExitCode=1; }
    }
    private static void Read()
    {
        using var ms=new MemoryStream();
        Console.OpenStandardInput().CopyTo(ms);
        ms.Position=0;
        var result=StormReplayPregame.Parse(ms);
        var g=result.ReplayBattleLobby;
        if(result.Status.ToString()!="Success" || g==null)
            throw new InvalidDataException(result.Status.ToString());
        Console.Write(JsonSerializer.Serialize(new {
            build=g.ReplayBuild,seed=g.RandomValue,map=g.MapTitle,
            players=g.StormPlayers.Select(p=>new {
                id=p.ToonHandle?.ToString()??"",name=p.BattleTagName??p.Name,
                team=(int)p.Team,owner=p.IsReplayOwner,kind=p.PlayerType.ToString(),
                hero=p.PlayerHero?.HeroAttributeId??"",party=p.PartyValue
            }).ToArray()
        }));
    }
}
