# GnoMojo: A little camera magic for GNOME

*A playful GTK camera studio with live effects, face-tracked lenses, scene replacement, and virtual camera output.*

GnoMojo turns a regular webcam into a small creative studio for GNOME. Pick a look, choose a scene, and send the finished picture to the video-call or streaming app you already use.

![GnoMojo’s camera studio and effect library](../screenshots/gnomojo-studio.png)

## Make the camera your own

The effect shelf ranges from familiar color treatments to more playful experiments: thermal color, comic-book edges, VHS scan lines, shifting rainbow hues, Matrix-style green trails, and a softly swirling dream portal. Face-tracked lenses add puppy ears, cat features, alien eyes, a royal crown, floating hearts, or black nerd glasses with a little strip of tape across the bridge.

For a different setting, GnoMojo can separate the person from the room and place them over a generated background. Choose an office, café, beach, forest, aurora, space station, or the deliberately cluttered Nerd Workshop, full of computers and electronics. The aurora and Nerd Workshop each have their own distinct scene artwork.

![GnoMojo’s scene backgrounds and virtual camera controls](../screenshots/gnomojo-filters-and-scenes.png)

## Ready for the apps you already use

GnoMojo can start with the first available camera, while still letting you select another device. When virtual camera output is enabled, other applications can select **GnoMojo Camera** as their video input. The virtual device is provided through GStreamer and `v4l2loopback`.

Effects, face tracking, and background replacement run on the computer. Camera frames are not uploaded to a service. The interface is built with GTK 4, and the application includes Swedish localization alongside its English interface.

GnoMojo is for video calls, streams, and the occasional meeting where a little cat filter feels appropriate. Find the source, packages, and setup instructions on [GitHub](https://github.com/yeager/gnomojo).

---

# GnoMojo: lite kameramagi för GNOME

*En lekfull GTK-kamerastudio med liveeffekter, ansiktsspårade linser, bakgrundsbyte och virtuell kamera.*

GnoMojo gör webbkameran till en liten kreativ studio för GNOME. Välj en effekt, byt miljö och skicka den färdiga bilden vidare till video- eller streamingappen du redan använder.

![GnoMojos kamerastudio och effektbibliotek](../screenshots/gnomojo-studio.png)

## Sätt din egen prägel på kameran

Effektbiblioteket blandar välbekanta färgfilter med mer lekfulla experiment: värmekamera, serietidningskanter, VHS-störningar, skiftande regnbågsfärger, gröna Matrix-spår och en mjukt virvlande drömportal. Ansiktsspårade linser lägger till hundvalpsöron, kattdrag, alienögon, en kungakrona, svävande hjärtan eller svarta nördglasögon med en liten tejpbit över näsbron.

Vill du byta miljö kan GnoMojo skilja personen från rummet och placera personen framför en genererad bakgrund. Välj mellan kontor, kafé, sandstrand, skog, norrsken, rymdstation eller den medvetet röriga Nördverkstaden, full av datorer och elektronik. Norrsken och Nördverkstaden har egna, tydligt olika bakgrundsbilder.

![GnoMojos bakgrundsscener och kontroller för virtuell kamera](../screenshots/gnomojo-filters-and-scenes.png)

## Fungerar med apparna du redan använder

GnoMojo kan starta med den första tillgängliga kameran, samtidigt som du kan välja en annan enhet manuellt. När den virtuella kameran är startad kan andra program välja **GnoMojo Camera** som videokälla. Funktionen använder GStreamer och `v4l2loopback`.

Effekter, ansiktsspårning och bakgrundsbyte körs lokalt på datorn. Kamerabilder laddas inte upp till någon tjänst. Gränssnittet är byggt med GTK 4 och appen har svensk lokalisering samt engelskt gränssnitt.

GnoMojo passar för videosamtal, streams och möten där ett kattfilter ibland känns helt rätt. Källkod, paket och installationsanvisningar finns på [GitHub](https://github.com/yeager/gnomojo).
